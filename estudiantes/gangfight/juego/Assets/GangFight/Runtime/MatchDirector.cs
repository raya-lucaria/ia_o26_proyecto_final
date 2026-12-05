using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEngine;
using UnityEngine.InputSystem;

namespace GangFight
{
    // Play session flow: title, match setup, countdown, rounds, results and pause. Owns the arena shown on
    // screen and swaps it when the stage or the players change.
    internal sealed partial class MatchDirector : MonoBehaviour
    {
        // Network is the screen for hosting or joining a match on another computer (MatchDirector.Net.cs).
        internal enum Phase { Title, Setup, Controls, Countdown, Fight, RoundOver, Results, Network }

        // Remote seats are played from the other computer, with the device named in Seat.Remote.
        internal enum SeatKind { Empty, Cpu, Keyboard, KeyboardLeft, KeyboardRight, Gamepad, Remote }

        internal struct Seat
        {
            public SeatKind Kind;
            // For a remote seat: the keyboard, keyboard half or gamepad used on the other computer.
            public SeatKind Remote;
            public int Level;
            // The pad that joined this seat; null takes the first free pad when the match starts.
            public Gamepad Device;
            // The luchador this seat plays (an index into Palette.All), and how it is dressed: a color for its outfit and
            // a tone for its dough (0 is the luchador's own).
            public int Look, Color, Skin;
            // A training bot or trained policy role instead of the stage-aware CPU brawler.
            public string Role;
        }

        internal static bool HasChampion => FighterAgent.LoadModel(FighterAgent.OzyRole) != null;
        internal static string ModelName(string role) => role switch
        {
            FighterAgent.OzyRole or "model:Champion" => "OZY_NN 5 M",
            FighterAgent.LstmRole => "LSTM piloto",
            FighterAgent.DenseRole => "NN 18,86 M",
            FighterAgent.RecurrentRole => "LSTM 10 M",
            FighterAgent.ExperimentV4Role => "NN V4 +10 M",
            FighterAgent.ExperimentV5Role => "NN V5 +10 M",
            _ => role.Substring(FighterAgent.IsObjectModel(role) ? 7 : 6)
        };

        internal static string ModelHint(string role) => role switch
        {
            FighterAgent.LstmRole or FighterAgent.RecurrentRole => "Red recurrente",
            FighterAgent.ExperimentV4Role => "Control · 526 entradas",
            FighterAgent.ExperimentV5Role => "Objetos · 565 entradas",
            _ => "Red densa"
        };

        // The team's MiniZero rivals: small networks trained for a 1v1 duel on the square training platform.
        private const string SessionMiniZeroRole = "minizero-v3-policy";
        internal static readonly (string Role, string Name)[] MiniZeroRivals =
        {
            ("minizero", "MiniZero"), ("minizero-policy", "MiniZero red sola"),
            ("minizero-v2-policy", "MiniZero v2"), (SessionMiniZeroRole, "MiniZero v3")
        };

        internal static string MiniZeroName(string role) => Array.Find(MiniZeroRivals, rival => rival.Role == role).Name;

        // Bots de reglas con genes evolucionados (algoritmo genético), cada uno con su genoma en Resources/Genomes.
        internal static readonly (string Role, string Name, string Hint)[] GeneticRivals =
        {
            ("genetic:Duelo", "Genético duelo", "Genes evolucionados para el 1 vs 1"),
            ("genetic:Grupo", "Genético grupo", "Genes evolucionados para 3 y 4"),
        };

        internal static string GeneticName(string role) => Array.Find(GeneticRivals, rival => rival.Role == role).Name;
        internal static string GeneticHint(string role) => Array.Find(GeneticRivals, rival => rival.Role == role).Hint;

        // Why the setup cannot start a match yet, or null when it can.
        internal string SetupProblem =>
            Players < 2 ? "FALTAN LUCHADORES"
            : MissingPads > 0 ? MissingPads == 1 ? "CONECTA UN MANDO" : $"CONECTA {MissingPads} MANDOS"
            : Seats.Any(seat => seat.Kind == SeatKind.Remote) && !HostConnected ? "FALTA LA OTRA COMPU"
            : !Seats.Any(seat => seat.Kind == SeatKind.Cpu && MiniZeroName(seat.Role) != null) ? null
            : Players != 2 ? "SOLO 1 CONTRA 1"
            : StageId != "plataforma" ? "SOLO EN PLATAFORMA"
            : null;

        private GangFightGame game;
        private string[] args;
        private RunOptions baseOptions;
        private Camera view;
        private CameraRig rig;
        private Effects effects;
        private Sfx sound;
        private GameHud hud;
        private ICommandSource[] humans;

        internal Phase State { get; private set; } = Phase.Title;
        internal Arena Arena { get; private set; }
        internal Camera View => view;
        internal bool Paused { get; private set; }
        internal int StageIndex;
        // Choices in the lobby's dressing room (the fighters' Costume, once it lands, takes the same counts).
        internal const int CostumeColors = Costume.Colors, CostumeSkins = Costume.Skins;
        internal readonly Seat[] Seats = new Seat[4];
        internal int RoundsToWin = 3;
        internal int[] Scores = new int[4];
        internal int[] SeatOfSlot = new int[4];
        internal float Timer { get; private set; }
        internal const float SuddenDeathAt = 75;
        internal int RoundWinner { get; private set; } = -2;
        internal int Champion { get; private set; } = -1;
        internal int MatchRound { get; private set; }
        // How much the interface's curtain covers the screen, hiding round resets and match starts.
        internal float Fade { get; private set; }
        // The running transition only swaps the stage behind a menu, so the menu stays in front of the curtain.
        internal bool BackdropTransition { get; private set; }
        private bool slowMotion;
        private float hitstopUntil;
        private Action pendingAction;
        private float transitionStarted = -1, fadeInFrom = -1, transitionFade;

        // Per-match stats shown on the champion screen.
        internal int[] Knockouts = new int[4], Ejections = new int[4];
        // The stats as the current round began, so restarting it can take back what it added.
        private int[] roundKnockouts = new int[4], roundEjections = new int[4];
        private string capture;
        private float[] captureTimes = Array.Empty<float>();
        private int captureIndex;
        private float captureClock;
        private RenderTexture captureTarget;
        private bool demo;
        private float benchSeconds = -1;
        private RenderTexture benchTarget, benchResolve;
        private Texture2D benchProbe;
        private readonly List<float> benchFrames = new();
        private string[] benchOff = Array.Empty<string>();
        private bool benchApplied;
        private int benchCount;
        private float pauseAt = -1, pausedRealTime;
        private GameObject titleSign;
        private TitleSigns.Shot titleShot;
        private float baseScale = 1;
        private float quitAfter = -1;

        public void Begin(GangFightGame owner, RunOptions options, string[] commandLine)
        {
            game = owner;
            args = commandLine;
            baseOptions = options;
            // The title shows a random stage unless one was asked for.
            StageIndex = Array.IndexOf(args, "--gf-stage") >= 0 ? Math.Max(0, Array.IndexOf(Stage.Ids, options.Stage))
                : new System.Random().Next(Stage.Ids.Length);
            Seats[0] = new Seat { Kind = SeatKind.Keyboard, Look = 0 };
            Seats[1] = new Seat { Kind = SeatKind.Cpu, Level = 2, Look = 1 };
            Seats[2] = new Seat { Kind = SeatKind.Cpu, Level = 2, Look = 2 };
            Seats[3] = new Seat { Kind = SeatKind.Empty, Level = 2, Look = 3 };
            StartCoroutine(FighterLook.Prewarm());

            view = Atmosphere.CreateCamera(transform);
            rig = view.gameObject.AddComponent<CameraRig>();
            effects = new Effects(transform, rig);
            sound = new Sfx(transform);
            capture = RunOptions.Read(args, "--gf-capture");
            if (capture != null)
                Application.runInBackground = true;
            string times = RunOptions.Read(args, "--gf-capture-at");
            if (capture != null)
            {
                Directory.CreateDirectory(capture);
                captureTimes = (times ?? "3").Split(',').Select(t => float.Parse(t, System.Globalization.CultureInfo.InvariantCulture)).ToArray();
                string every = RunOptions.Read(args, "--gf-capture-every");
                if (every != null)
                {
                    // A frame sequence for video: --gf-capture-at gives the start time.
                    float step = float.Parse(every, System.Globalization.CultureInfo.InvariantCulture);
                    int count = int.Parse(RunOptions.Read(args, "--gf-capture-count", "120"));
                    float start = captureTimes[0];
                    captureTimes = Enumerable.Range(0, count).Select(i => start + i * step).ToArray();
                }
                if (Application.isBatchMode)
                {
                    int width = int.Parse(RunOptions.Read(args, "--gf-capture-width", "1600"));
                    int height = int.Parse(RunOptions.Read(args, "--gf-capture-height", "900"));
                    captureTarget = new RenderTexture(width, height, 24, RenderTextureFormat.ARGB32) { antiAliasing = 1 };
                    view.targetTexture = captureTarget;
                    // Render textures skip MSAA here, so smooth edges with SMAA instead.
                    var data = UnityEngine.Rendering.Universal.CameraExtensions.GetUniversalAdditionalCameraData(view);
                    data.antialiasing = UnityEngine.Rendering.Universal.AntialiasingMode.SubpixelMorphologicalAntiAliasing;
                    data.antialiasingQuality = UnityEngine.Rendering.Universal.AntialiasingQuality.High;
                }
            }
            hud = gameObject.AddComponent<GameHud>();
            hud.Connect(this, captureTarget ? view : null);

            string zoom = RunOptions.Read(args, "--gf-zoom");
            if (zoom != null)
                rig.Zoom = float.Parse(zoom, System.Globalization.CultureInfo.InvariantCulture);
            string screen = RunOptions.Read(args, "--gf-screen", Array.IndexOf(args, "--gf-play") >= 0 ? "match" : "title");
            string rounds = RunOptions.Read(args, "--gf-rounds");
            if (rounds != null)
                RoundsToWin = Mathf.Clamp(int.Parse(rounds), 1, 99);
            string scale = RunOptions.Read(args, "--gf-timescale");
            if (scale != null)
                Time.timeScale = baseScale = float.Parse(scale, System.Globalization.CultureInfo.InvariantCulture);
            string bench = RunOptions.Read(args, "--gf-bench");
            if (bench != null)
            {
                // Renders every frame offscreen (1080p with 4x MSAA unless told otherwise) to measure the sustained frame rate.
                benchSeconds = float.Parse(bench, System.Globalization.CultureInfo.InvariantCulture);
                // --gf-bench-off ssao,post,msaa,... switches parts of the frame off to find what costs the most.
                benchOff = RunOptions.Read(args, "--gf-bench-off")?.Split(',') ?? Array.Empty<string>();
                // --gf-bench-size 2560x1664 measures at a laptop's native resolution instead of 1080p.
                string[] size = RunOptions.Read(args, "--gf-bench-size", "1920x1080").Split('x');
                int width = int.Parse(size[0]), height = int.Parse(size[1]);
                benchTarget = new RenderTexture(width, height, 24, RenderTextureFormat.ARGB32) { antiAliasing = BenchOff("msaa") ? 1 : 4 };
                benchResolve = new RenderTexture(width, height, 0, RenderTextureFormat.ARGB32);
                benchProbe = new Texture2D(1, 1, TextureFormat.RGBA32, false);
            }
            string pause = RunOptions.Read(args, "--gf-pause-at");
            if (pause != null)
                pauseAt = float.Parse(pause, System.Globalization.CultureInfo.InvariantCulture);
            string quit = RunOptions.Read(args, "--gf-quit-after");
            if (quit != null)
                quitAfter = float.Parse(quit, System.Globalization.CultureInfo.InvariantCulture);
            if (Array.IndexOf(args, "--gf-demo") >= 0)
            {
                demo = true;
                Seats[0] = new Seat { Kind = SeatKind.Cpu, Level = 3, Look = 0 };
                Seats[3] = new Seat { Kind = SeatKind.Cpu, Level = 2, Look = 3 };
                screen = "match";
            }
            string seatList = RunOptions.Read(args, "--gf-seats");
            if (seatList != null)
                ParseSeats(seatList);
            string castList = RunOptions.Read(args, "--gf-cast");
            if (castList != null)
            {
                string[] looks = castList.Split(',');
                for (int i = 0; i < 4 && i < looks.Length; i++)
                    Seats[i].Look = Mathf.Clamp(int.Parse(looks[i]), 0, Palette.All.Length - 1);
            }
            string opponents = RunOptions.Read(args, "--gf-opponents");
            if (opponents != null)
            {
                // Compatibility with the original command line: you on the keyboard against these rivals.
                string[] list = opponents.Split(',');
                Seats[0] = new Seat { Kind = SeatKind.Keyboard };
                for (int i = 1; i < 4; i++)
                {
                    string role = i - 1 < list.Length ? list[i - 1] : null;
                    Seats[i] = role == null ? new Seat { Kind = SeatKind.Empty, Level = 2 }
                        : role.StartsWith("brawler", StringComparison.Ordinal) ? new Seat { Kind = SeatKind.Cpu, Level = BrawlerBot.LevelOf(role) }
                        : new Seat { Kind = SeatKind.Cpu, Level = 2, Role = role };
                    Seats[i].Look = i;
                }
                screen = "match";
            }
            screen = BeginNetwork(screen);
            if (screen is "match" or "round" or "results")
            {
                StartMatch();
                if (screen != "match")
                    Preview(screen == "results");
            }
            else
            {
                ShowAttract();
                State = screen switch { "setup" => Phase.Setup, "controls" => Phase.Controls, "network" => Phase.Network, _ => Phase.Title };
            }
            // Scripted check with virtual pads; see PadScript.
            if (Array.IndexOf(args, "--gf-pad-script") >= 0)
                gameObject.AddComponent<PadScript>().Run(this);
            sound.PlayMusic(true);
            Debug.Log($"GANGFIGHT_READY {Time.realtimeSinceStartup:F2}s");
        }

        private void ParseSeats(string list)
        {
            string[] parts = list.Split(',');
            for (int i = 0; i < 4; i++)
            {
                string part = i < parts.Length ? parts[i] : "empty";
                int look = Seats[i].Look;
                Seats[i] = part switch
                {
                    "keyboard" => new Seat { Kind = SeatKind.Keyboard },
                    "left" => new Seat { Kind = SeatKind.KeyboardLeft },
                    "right" => new Seat { Kind = SeatKind.KeyboardRight },
                    "pad" => new Seat { Kind = SeatKind.Gamepad },
                    "net" => new Seat { Kind = SeatKind.Remote, Remote = SeatKind.Keyboard, Level = 2 },
                    "net-left" => new Seat { Kind = SeatKind.Remote, Remote = SeatKind.KeyboardLeft, Level = 2 },
                    "net-right" => new Seat { Kind = SeatKind.Remote, Remote = SeatKind.KeyboardRight, Level = 2 },
                    "net-pad" => new Seat { Kind = SeatKind.Remote, Remote = SeatKind.Gamepad, Level = 2 },
                    "cpu1" => new Seat { Kind = SeatKind.Cpu, Level = 1 },
                    "cpu3" => new Seat { Kind = SeatKind.Cpu, Level = 3 },
                    "cpu" or "cpu2" => new Seat { Kind = SeatKind.Cpu, Level = 2 },
                    // Cualquier bot o modelo por su rol, p. ej. --gf-seats genetic:Duelo,cpu3,genetic:Grupo,cpu
                    _ when part.StartsWith("genetic:", StringComparison.Ordinal) || FighterAgent.IsModelRole(part) || MiniZeroName(part) != null
                        => new Seat { Kind = SeatKind.Cpu, Level = 2, Role = part },
                    _ => new Seat { Kind = SeatKind.Empty, Level = 2 }
                };
                Seats[i].Look = look;
            }
        }

        internal string StageId => Stage.Ids[StageIndex];

        // ---------- Lobby ----------
        // The setup is a lobby: the seated luchadores stand on the chosen stage, each over their own card.
        // LobbyPuppet keeps them from walking (the menu uses those controls) and lets players wave with their device.
        private ICommandSource[] lobbySources;
        private int lobbyKey, lobbyWanted;
        private float lobbyChangedAt;

        internal bool LobbyShown => lobbySources != null;

        private void ShowLobby()
        {
            var roles = new List<string>();
            var sources = new List<ICommandSource>();
            var cast = new List<int>();
            for (int i = 0; i < 4; i++)
            {
                Seat seat = Seats[i];
                if (seat.Kind == SeatKind.Empty)
                    continue;
                SeatOfSlot[roles.Count] = i;
                roles.Add("keyboard");
                cast.Add(seat.Look);
                ICommandSource device = seat.Kind switch
                {
                    SeatKind.Gamepad when seat.Device != null && seat.Device.added => new GamepadCommands(seat.Device),
                    SeatKind.Keyboard or SeatKind.KeyboardLeft or SeatKind.KeyboardRight => new KeyboardCommands(LayoutOf(i)),
                    _ => null
                };
                sources.Add(new LobbyPuppet(device, i));
            }
            int key = LobbyKey();
            if (roles.Count == 0)
            {
                // Nobody seated: the CPU brawl keeps the stage busy.
                ShowAttract();
                lobbyKey = key;
                return;
            }
            if (roles.Count == 1)
            {
                // A round needs two fighters: a sparring partner in a free luchador stands by, with no seat and no name.
                SeatOfSlot[1] = -1;
                roles.Add("keyboard");
                sources.Add(new LobbyPuppet(null, 5));
                cast.Add(Enumerable.Range(0, Palette.All.Length).First(look => !cast.Contains(look)));
            }
            humans = null;
            // Set first, so a stage that fails to build is not retried every frame.
            lobbyKey = key;
            RunOptions options = Options(roles.ToArray(), false);
            RetireArena();
            UseArena(new Arena(game.transform, Vector3.zero, options, 0, null, sources.ToArray(), null, cast.ToArray(), CostumesFor(cast)));
            lobbySources = sources.ToArray();
            titleSign = null;
            rig.Orbit = false;
            Arena.ControlsLocked = false;
            LineUp();
        }

        // Who the lobby shows: who sits where, with which device. What they wear changes on the spot (DressLobby).
        private int LobbyKey()
        {
            int key = StageIndex;
            foreach (Seat seat in Seats)
                key = key * 31 + (seat.Kind == SeatKind.Empty ? -1 : (int)seat.Kind * 64) + (seat.Device?.deviceId ?? 0) * 7;
            return key;
        }

        // What each slot wears: the luchador cast for it, in the color and dough its seat picked.
        private Costume[] CostumesFor(IReadOnlyList<int> cast)
        {
            var costumes = new Costume[cast.Count];
            for (int slot = 0; slot < cast.Count; slot++)
            {
                int seat = SeatOfSlot[slot];
                costumes[slot] = seat >= 0 && seat < Seats.Length && Seats[seat].Kind != SeatKind.Empty
                    ? new Costume(cast[slot], Seats[seat].Color, Seats[seat].Skin) : new Costume(cast[slot]);
            }
            return costumes;
        }

        // The dressing room: the fighter on the stage changes clothes the moment its seat picks something else.
        private void DressLobby()
        {
            for (int slot = 0; slot < Arena.Count; slot++)
            {
                int seat = SeatOfSlot[slot];
                if (seat < 0)
                {
                    // The sparring partner never wears what the only player picked.
                    if (slot > 0 && Arena.PaletteOf(slot) == Arena.PaletteOf(0))
                        Arena.Dress(slot, new Costume(Arena.PaletteOf(0) + 1));
                    continue;
                }
                Arena.Dress(slot, new Costume(Seats[seat].Look, Seats[seat].Color, Seats[seat].Skin));
            }
        }

        // The menus' backdrop: the lobby in the setup, the CPU brawl elsewhere. Seat changes rebuild the lobby once they
        // settle; the stage is cached by then, so the rebuild is quick.
        private void UpdateBackdrop()
        {
            if (!InMenu || pendingAction != null || Mirroring || Arena == null)
                return;
            if (State != Phase.Setup)
            {
                if (LobbyShown)
                    Transition(ShowAttract, true);
                return;
            }
            int key = LobbyKey();
            if (!LobbyShown && key != lobbyKey)
            {
                Transition(ShowLobby, true);
                return;
            }
            if (key == lobbyKey)
            {
                if (LobbyShown)
                    DressLobby();
                return;
            }
            if (key != lobbyWanted)
            {
                lobbyWanted = key;
                lobbyChangedAt = Time.unscaledTime;
            }
            else if (Time.unscaledTime - lobbyChangedAt > .35f)
                ShowLobby();
        }

        // --gf-screen round or results: a fresh match that opens on the end of a round or on the champion screen, with
        // made-up scores, to look at those screens without playing a match through.
        private void Preview(bool champion)
        {
            for (int slot = 0; slot < Scores.Length; slot++)
            {
                Scores[slot] = champion ? (slot == 0 ? RoundsToWin : (slot * 2 + 1) % RoundsToWin) : slot == 1 ? 1 : 0;
                Knockouts[slot] = (5 - slot) % 4;
                Ejections[slot] = (slot + 2) % 3;
            }
            MatchRound = champion ? RoundsToWin + 1 : 2;
            RoundWinner = champion ? 0 : 1;
            Champion = champion ? 0 : -1;
            State = champion ? Phase.Results : Phase.RoundOver;
            Timer = 0;
            effects.Confetti(Arena.Get(RoundWinner).Position);
        }

        private RunOptions Options(string[] roles, bool manual)
        {
            RunOptions options = RunOptions.Parse(args, true);
            options.Roles = roles;
            options.Fighters = roles.Length;
            options.Stage = StageId;
            options.Brawl = true;
            options.ManualRounds = manual;
            // Every match plays out differently unless a seed was given for a reproducible run.
            if (Array.IndexOf(args, "--gf-seed") < 0)
                options.Seed = new System.Random().Next();
            return options;
        }

        // Background brawl of four CPUs behind the menus, with a random cast of luchadores. The title also writes the
        // game's name into the stage (TitleSigns).
        private void ShowAttract()
        {
            humans = null;
            lobbySources = null;
            lobbyKey = int.MinValue;
            RunOptions options = Options(new[] { "brawler:2", "brawler:3", "brawler:2", "brawler:1" }, false);
            var cast = Enumerable.Range(0, Palette.All.Length).OrderBy(_ => UnityEngine.Random.value).Take(4).ToArray();
            RetireArena();
            UseArena(new Arena(game.transform, Vector3.zero, options, 0, null, null, null, cast));
            titleSign = TitleSigns.Build(Arena, out titleShot);
            rig.Orbit = true;
            Arena.ControlsLocked = false;
            for (int i = 0; i < 4; i++)
                SeatOfSlot[i] = i;
        }

        // Destroy only happens at the end of the frame, but the next arena captures its reflections as soon as
        // it is built: switch the old one off first so its scenery and lights stay out of that capture.
        private void RetireArena()
        {
            if (Arena != null)
                Arena.Root.SetActive(false);
        }

        private void UseArena(Arena next)
        {
            if (Arena != null)
            {
                Destroy(Arena.Root);
                effects.Connect(null);
                // The meshes, materials and textures built for that stage outlive its objects: every stage change,
                // rematch and demo loop kept about 75 MB more until they are unloaded.
                unloadQueued = true;
                if (!unloading)
                    StartCoroutine(UnloadOldArenas());
            }
            Arena = next;
            game.UseArena(next);
            Atmosphere.Apply(next.Stage.Ambience, next.Root.transform);
            rig.Connect(view, next);
            effects.Connect(next);
            next.Happened += OnArenaEvent;
            if (Array.IndexOf(args, "--gf-trace") >= 0)
                next.Happened += e => Debug.Log($"GANGFIGHT_EVENT t={Time.time:F2} tick={next.RoundTicks} {e.Type} slot={e.Slot} other={e.Other} " +
                    $"impulse={e.Impulse:F2} pos={e.Position}");
            sound.Crowd(next.Stage is RingStage ? .32f : 0);
            sound.Ambience(next.Stage.Id);
        }

        private bool unloadQueued, unloading;

        private IEnumerator UnloadOldArenas()
        {
            unloading = true;
            while (unloadQueued)
            {
                unloadQueued = false;
                // Destroy runs at the end of the frame; only then are the old stage's assets unreferenced.
                yield return null;
                yield return Resources.UnloadUnusedAssets();
            }
            unloading = false;
        }

        internal string NameOf(int slot)
        {
            if (Arena == null || slot < 0 || slot >= Arena.Count)
                return "";
            return Palette.All[Arena.PaletteOf(slot)].Name;
        }

        internal Color ColorOf(int slot) =>
            Arena == null || slot < 0 || slot >= Arena.Count ? Color.white : Palette.All[Arena.PaletteOf(slot)].Suit;

        // A text-friendly color: the suit when it is bright enough, otherwise the trim.
        internal Color AccentOf(int slot)
        {
            if (Arena == null || slot < 0 || slot >= Arena.Count)
                return Color.white;
            Palette look = Palette.All[Arena.PaletteOf(slot)];
            float luminance = .2126f * look.Suit.r + .7152f * look.Suit.g + .0722f * look.Suit.b;
            return luminance < .28f ? look.Trim : look.Suit;
        }

        // Next luchador for a seat, skipping the ones other occupied seats already wear.
        internal void ChangeLook(int seat, int delta = 1)
        {
            Seats[seat].Look = FreeLook(seat, Seats[seat].Look + delta, delta);
            sound.Play(sound.Grab, .5f, 1.3f, 0);
        }

        // The first luchador from `start` on, stepping by `delta`, that no other occupied seat wears.
        private int FreeLook(int seat, int start, int delta)
        {
            int look = start;
            for (int i = 0; i < Palette.All.Length; i++, look += delta)
            {
                int candidate = (look % Palette.All.Length + Palette.All.Length) % Palette.All.Length;
                if (!Seats.Where((s, index) => index != seat && s.Kind != SeatKind.Empty).Any(s => s.Look == candidate))
                    return candidate;
            }
            return (start % Palette.All.Length + Palette.All.Length) % Palette.All.Length;
        }

        // A seat that becomes occupied keeps its luchador unless another seat already wears it.
        private void KeepLookUnique(int seat) => Seats[seat].Look = FreeLook(seat, Seats[seat].Look, 1);

        internal string ControllerOf(int slot)
        {
            if (Arena == null || slot < 0 || slot >= Arena.Count)
                return "";
            if (InMenu)
                return "CPU";
            Seat seat = Seats[SeatOfSlot[slot]];
            if (seat.Kind == SeatKind.Remote)
                return Mirroring ? $"J{SeatOfSlot[slot] + 1} · Tú" : $"J{SeatOfSlot[slot] + 1} · En red";
            if (seat.Kind == SeatKind.Cpu && seat.Role != null)
                return FighterAgent.IsModelRole(seat.Role) ? $"CPU · {ModelName(seat.Role)}"
                    : MiniZeroName(seat.Role) is { } zero ? $"CPU · {zero}"
                    : GeneticName(seat.Role) is { } genetic ? $"CPU · {genetic}" : $"CPU · bot {seat.Role}";
            return seat.Kind switch
            {
                SeatKind.Cpu => seat.Level switch { 1 => "CPU fácil", 3 => "CPU difícil", _ => "CPU" },
                SeatKind.Gamepad => $"J{SeatOfSlot[slot] + 1} · {Pads.NameOf(PadOfSlot(slot) ?? seat.Device)}",
                _ => $"J{SeatOfSlot[slot] + 1}"
            };
        }

        internal int Players => Seats.Count(seat => seat.Kind != SeatKind.Empty);

        // The keys a keyboard seat plays with. Two people on one keyboard split it in halves, and a full-keyboard
        // seat takes the half that no other seat asked for, so the two never share keys.
        internal KeyboardLayout LayoutOf(int seat)
        {
            int keyboards = 0;
            bool leftTaken = false;
            foreach (Seat other in Seats)
            {
                if (other.Kind is SeatKind.Keyboard or SeatKind.KeyboardLeft or SeatKind.KeyboardRight)
                    keyboards++;
                leftTaken |= other.Kind == SeatKind.KeyboardLeft;
            }
            for (int i = 0; i < Seats.Length; i++)
            {
                KeyboardLayout layout = Seats[i].Kind switch
                {
                    SeatKind.KeyboardLeft => KeyboardLayout.Left,
                    SeatKind.KeyboardRight => KeyboardLayout.Right,
                    SeatKind.Keyboard when keyboards > 1 => leftTaken ? KeyboardLayout.Right : KeyboardLayout.Left,
                    _ => KeyboardLayout.Full
                };
                if (Seats[i].Kind == SeatKind.Keyboard && layout == KeyboardLayout.Left)
                    leftTaken = true;
                if (i == seat)
                    return layout;
            }
            return KeyboardLayout.Full;
        }

        internal void StartMatch()
        {
            var roles = new List<string>();
            var sources = new List<ICommandSource>();
            var cast = new List<int>();
            var claimed = new HashSet<Gamepad>();
            for (int i = 0; i < 4; i++)
            {
                Seat seat = Seats[i];
                if (seat.Kind == SeatKind.Empty)
                    continue;
                SeatOfSlot[roles.Count] = i;
                cast.Add(seat.Look);
                switch (seat.Kind)
                {
                    case SeatKind.Remote when host != null:
                        // Played from the other computer: its controls arrive over the network.
                        roles.Add("keyboard");
                        sources.Add(host.Seat(i));
                        break;
                    case SeatKind.Cpu:
                    case SeatKind.Remote:
                        roles.Add(seat.Role != null && (!FighterAgent.IsModelRole(seat.Role) || FighterAgent.LoadModel(seat.Role) != null)
                            ? seat.Role : $"brawler:{seat.Level}");
                        sources.Add(null);
                        break;
                    case SeatKind.Gamepad:
                    {
                        roles.Add("keyboard");
                        Gamepad pad = PadForSeat(i, claimed);
                        if (pad != null)
                            claimed.Add(pad);
                        Seats[i].Device = pad;
                        sources.Add(new GamepadCommands(pad));
                        break;
                    }
                    default:
                        roles.Add("keyboard");
                        sources.Add(new KeyboardCommands(LayoutOf(i)));
                        break;
                }
            }
            while (roles.Count < 2)
            {
                SeatOfSlot[roles.Count] = roles.Count;
                roles.Add("brawler:2");
                sources.Add(null);
                cast.Add(Enumerable.Range(0, Palette.All.Length).First(look => !cast.Contains(look)));
            }
            // Two seats wearing the same luchador would be confusing: give later duplicates a free one.
            for (int i = 1; i < cast.Count; i++)
                if (cast.Take(i).Contains(cast[i]))
                    cast[i] = Enumerable.Range(0, Palette.All.Length).First(look => !cast.Contains(look));
            humans = sources.ToArray();
            // A rematch replaces the pads' command sources: stop any rumble the old ones were still playing.
            PadFeedback.SilenceAll();
            InputSystem.ResetHaptics();
            RetireArena();
            RunOptions options = Options(roles.ToArray(), true);
            UseArena(new Arena(game.transform, Vector3.zero, options, 0, null, humans, null, cast.ToArray(), CostumesFor(cast)));
            host?.Watch(Arena, Describe(options, cast));
            rig.Orbit = false;
            Scores = new int[roles.Count];
            Knockouts = new int[roles.Count];
            Ejections = new int[roles.Count];
            Champion = -1;
            MatchRound = 0;
            BeginRound(false);
        }

        private void BeginRound(bool reset)
        {
            if (reset)
                Arena.Reset();
            MatchRound++;
            RoundWinner = -2;
            Arena.ControlsLocked = true;
            State = Phase.Countdown;
            Timer = 0;
            SetSlowMotion(false);
            roundKnockouts = (int[])Knockouts.Clone();
            roundEjections = (int[])Ejections.Clone();
        }

        private void Rumble(int slot, float low, float high, float seconds)
        {
            if (humans != null && slot >= 0 && slot < humans.Length && humans[slot] is GamepadCommands { Connected: true } pad)
                PadFeedback.For(pad.Device).Rumble(low, high, seconds);
        }

        private void OnArenaEvent(ArenaEvent e)
        {
            if (sound == null)
                return;
            if (e.Type.EndsWith("_hit", StringComparison.Ordinal))
            {
                Rumble(e.Slot, .15f, .3f, .07f);
                Rumble(e.Other, e.Knockout ? .9f : .45f, e.Knockout ? .7f : .35f, e.Knockout ? .32f : .13f);
            }
            else if (e.Type is "fell" or "grip_lost")
                Rumble(e.Slot, .7f, .2f, e.Type == "fell" ? .45f : .12f);
            switch (e.Type)
            {
                case "punch_left_hit":
                case "punch_right_hit":
                    sound.Play(sound.Punch, .55f + Mathf.Clamp01(e.Impulse * .1f) * .4f, e.Knockout ? .8f : 1.05f);
                    Hitstop(e.Knockout ? .13f : e.Impulse > 18 ? .05f : 0);
                    break;
                case "kick_hit":
                case "headbutt_hit":
                case "prop_hit":
                    sound.Play(sound.Kick, .75f, e.Knockout ? .75f : .95f);
                    Hitstop(e.Knockout ? .14f : e.Impulse > 18 ? .06f : .03f);
                    break;
                case "punch_left":
                case "punch_right":
                case "kick":
                case "headbutt":
                    sound.Play(sound.Whoosh, .22f, 1.1f, .15f);
                    break;
                case "jump":
                    sound.Play(sound.Jump, .22f, 1, .12f);
                    break;
                case "land":
                    sound.Play(sound.Land, .4f);
                    break;
                case "grab_left":
                case "grab_right":
                    sound.Play(sound.Grab, .3f, 1, .2f);
                    break;
                case "throw":
                    sound.Play(sound.Throw, .5f);
                    break;
                case "grip_lost":
                    sound.Play(sound.Grab, .45f, .6f, .1f);
                    break;
                case "ko":
                    if (State is Phase.Fight && e.Other >= 0 && e.Other < Knockouts.Length)
                        Knockouts[e.Other]++;
                    sound.Play(sound.Knockout, .65f);
                    if (Arena.Stage is RingStage)
                        sound.Play(sound.Cheer, .5f);
                    break;
                case "fell":
                    if (State is Phase.Fight && e.Other >= 0 && e.Other < Ejections.Length)
                        Ejections[e.Other]++;
                    sound.Play(Arena.Stage.HasWater ? sound.Splash : Arena.Stage is VolcanoStage ? sound.Sizzle : sound.Fall, .6f);
                    // The fall that decides the round plays in slow motion. "fell" is raised before the fighter is
                    // marked out, so count on the result rather than on who is still standing.
                    if (State == Phase.Fight && Arena.Finished)
                        SetSlowMotion(true);
                    break;
                // The volcano rumbles before its burning rocks land.
                case "retumbo":
                    sound.Play(sound.Quake, .9f, 1, .05f);
                    rig.Shake(.45f);
                    RumbleAll(.55f, .1f, 1.1f);
                    break;
                case "impacto":
                    sound.Play(sound.Boom, .8f);
                    rig.Shake(.6f);
                    RumbleAll(.8f, .4f, .25f);
                    break;
            }
        }

        private void RumbleAll(float low, float high, float seconds)
        {
            for (int slot = 0; humans != null && slot < humans.Length; slot++)
                Rumble(slot, low, high, seconds);
        }

        private void SetSlowMotion(bool on)
        {
            slowMotion = on;
            ApplyTimeScale();
        }

        // A short freeze on heavy hits sells the impact; knockouts freeze a little longer.
        private void Hitstop(float seconds)
        {
            if (seconds <= 0 || State != Phase.Fight)
                return;
            hitstopUntil = Mathf.Max(hitstopUntil, Time.unscaledTime + seconds);
            ApplyTimeScale();
        }

        private void ApplyTimeScale()
        {
            // A joining computer follows the host's time scale (pause, hitstop, slow motion) from its snapshots.
            if (Mirroring)
                return;
            float scale = Paused ? 0 : Time.unscaledTime < hitstopUntil ? .04f : slowMotion ? .35f : 1;
            Time.timeScale = scale * baseScale;
        }

        internal void TogglePause()
        {
            if (InMenu || State == Phase.Results)
                return;
            Paused = !Paused;
            if (Paused)
            {
                PadFeedback.SilenceAll();
                InputSystem.ResetHaptics();
            }
            else if (humans != null)
                // A, Space, Enter or B that left the pause must not make a fighter jump or spin on the way back.
                foreach (ICommandSource source in humans)
                    source?.Resume();
            ApplyTimeScale();
            sound.Play(sound.Click, .5f, 1, 0);
        }

        internal void RestartRound() => Transition(() =>
        {
            Paused = false;
            // The same round starts over: the point it may already have given and the knockouts it added are
            // taken back, and the round number stays.
            if (State == Phase.RoundOver && RoundWinner >= 0)
                Scores[RoundWinner]--;
            Array.Copy(roundKnockouts, Knockouts, Knockouts.Length);
            Array.Copy(roundEjections, Ejections, Ejections.Length);
            MatchRound--;
            Arena.Restart();
            BeginRound(false);
        });

        // Close the curtain, run the change while hidden, then open it again. `backdrop` marks a change that only swaps
        // the stage behind the menu; a real transition, such as starting the fight, takes the place of a pending one.
        internal void Transition(Action action, bool backdrop = false)
        {
            if (pendingAction != null && (backdrop || !BackdropTransition))
                return;
            pendingAction = action;
            BackdropTransition = backdrop;
            transitionStarted = Time.unscaledTime;
        }

        private void UpdateTransition()
        {
            if (pendingAction != null)
            {
                float t = Time.unscaledTime - transitionStarted;
                transitionFade = Mathf.Clamp01(t / .22f);
                if (t >= .25f)
                {
                    Action action = pendingAction;
                    pendingAction = null;
                    fadeInFrom = Time.unscaledTime;
                    action();
                }
            }
            else if (fadeInFrom > 0)
            {
                float t = Time.unscaledTime - fadeInFrom;
                transitionFade = 1 - Mathf.Clamp01(t / .35f);
                if (t > .35f)
                    fadeInFrom = -1;
            }
            else
                transitionFade = 0;
            if (Paused || InMenu || State == Phase.Results)
                Fade = transitionFade;
        }

        internal void ToMenu()
        {
            PadFeedback.SilenceAll();
            InputSystem.ResetHaptics();
            Paused = false;
            slowMotion = false;
            hitstopUntil = 0;
            ApplyTimeScale();
            State = Phase.Setup;
            ShowLobby();
        }

        internal void ToTitle()
        {
            State = Phase.Title;
        }

        internal void Quit()
        {
            Application.Quit();
        }

        internal bool MusicOn => sound.MusicOn;

        internal void ToggleMusic()
        {
            sound.ToggleMusic();
            sound.Play(sound.Click, .5f, 1, 0);
        }

        internal void ToggleFullscreen()
        {
            UnityEngine.Screen.fullScreen = !UnityEngine.Screen.fullScreen;
            sound.Play(sound.Click, .5f, 1, 0);
        }

        internal void ChangeStage(int delta)
        {
            StageIndex = (StageIndex + delta + Stage.Ids.Length) % Stage.Ids.Length;
            Transition(() =>
            {
                if (State == Phase.Setup)
                    ShowLobby();
                else if (InMenu)
                    ShowAttract();
            }, true);
            sound.Play(sound.Click, .5f, 1, 0);
        }

        internal void ChangeSeat(int seat, int delta)
        {
            // Cycle: empty, CPU easy/normal/hard, trained AI, MiniZero, keyboard, left half, right half, gamepads.
            var options = new List<Seat> { new() { Kind = SeatKind.Empty, Level = 2 } };
            for (int level = 1; level <= 3; level++)
                options.Add(new Seat { Kind = SeatKind.Cpu, Level = level });
            options.Add(new Seat { Kind = SeatKind.Keyboard });
            options.Add(new Seat { Kind = SeatKind.KeyboardLeft });
            options.Add(new Seat { Kind = SeatKind.KeyboardRight });
            options.Add(new Seat { Kind = SeatKind.Gamepad });
            // While hosting, a seat can also be played from the other computer.
            if (host != null)
                foreach (SeatKind device in new[] { SeatKind.Keyboard, SeatKind.KeyboardLeft, SeatKind.KeyboardRight, SeatKind.Gamepad })
                    options.Add(new Seat { Kind = SeatKind.Remote, Remote = device, Level = 2 });
            int modelIndex = 4;
            foreach (string role in FighterAgent.SessionModelRoles)
                if (FighterAgent.LoadModel(role) != null)
                    options.Insert(modelIndex++, new Seat { Kind = SeatKind.Cpu, Level = 2, Role = role });
            int rivals = options.FindLastIndex(o => o.Kind == SeatKind.Cpu) + 1;
            foreach (var (role, _, _) in GeneticRivals)
                if (Genetic.GenomeLibrary.Exists(role.Substring(8)))
                    options.Insert(rivals++, new Seat { Kind = SeatKind.Cpu, Level = 2, Role = role });
            if (MiniZero.MiniZeroBot.AvailableV3)
                options.Insert(rivals, new Seat { Kind = SeatKind.Cpu, Level = 2, Role = SessionMiniZeroRole });
            int current = options.FindIndex(o => o.Kind == Seats[seat].Kind && o.Role == Seats[seat].Role &&
                (o.Kind != SeatKind.Cpu || o.Level == Seats[seat].Level) && (o.Kind != SeatKind.Remote || o.Remote == Seats[seat].Remote));
            int next = (Math.Max(0, current) + delta + options.Count) % options.Count;
            Seat kept = Seats[seat];
            Seats[seat] = options[next];
            Seats[seat].Look = kept.Look;
            Seats[seat].Color = kept.Color;
            Seats[seat].Skin = kept.Skin;
            BindFreePad(seat);
            if (Seats[seat].Kind != SeatKind.Empty)
                KeepLookUnique(seat);
            sound.Play(sound.Click, .5f, 1, 0);
        }

        internal void ChangeColor(int seat, int delta)
        {
            Seats[seat].Color = (Seats[seat].Color + delta + CostumeColors) % CostumeColors;
            sound.Play(sound.Grab, .45f, 1.4f, 0);
        }

        internal void ChangeSkin(int seat, int delta)
        {
            Seats[seat].Skin = (Seats[seat].Skin + delta + CostumeSkins) % CostumeSkins;
            sound.Play(sound.Grab, .45f, 1.2f, 0);
        }

        internal void ChangeRounds(int delta)
        {
            RoundsToWin = Mathf.Clamp(RoundsToWin + delta, 1, 9);
            sound.Play(sound.Click, .5f, 1, 0);
        }

        internal void Confirm() => sound.Play(sound.Click, .7f, 1.3f, 0);

        internal void OpenSetup()
        {
            State = Phase.Setup;
            Confirm();
        }

        internal void OpenControls()
        {
            State = Phase.Controls;
            Confirm();
        }

        private void Update()
        {
            UpdateNetwork();
            if (humans != null && !Paused)
            {
                float yaw = ViewYaw();
                foreach (ICommandSource source in humans)
                {
                    // A joining computer samples its pads for the host (NetClient), also relative to its camera.
                    if (source is GamepadCommands pad)
                        pad.ViewYaw = yaw;
                    // A joining computer only rumbles its pads; its controls travel to the host instead. Menu buttons
                    // pressed while paused are not fighter input (see Resume).
                    if (!Mirroring)
                        source?.Poll();
                }
            }
            UpdatePads();
            UpdateTransition();
            UpdateBackdrop();
            if (State == Phase.Setup && lobbySources != null)
                foreach (ICommandSource source in lobbySources)
                    source.Poll();
            // The name in the stage and its shot belong to the title screen only.
            bool onTitle = State == Phase.Title && titleSign;
            if (titleSign && titleSign.activeSelf != onTitle)
                titleSign.SetActive(onTitle);
            rig.ShotPosition = onTitle ? titleShot.Position : null;
            rig.ShotTarget = titleShot.Target;
            rig.ShotFov = titleShot.Fov;
            if (State == Phase.Setup && lobbySources != null && Arena.Places != null)
            {
                KeepLobby();
                rig.ShotPosition = LobbyShot(out Vector3 target);
                rig.ShotTarget = target;
                rig.ShotFov = LobbyFov;
            }

            if (MenuInput.Pause() && State is Phase.Countdown or Phase.Fight or Phase.RoundOver)
            {
                // The host owns the pause; the joining computer opens its own small menu instead.
                if (Mirroring)
                    ClientMenu = !ClientMenu;
                else
                    TogglePause();
            }
            if (Input.GetKeyDown(KeyCode.M) && !TypingAddress)
                ToggleMusic();
            bool alt = Input.GetKey(KeyCode.LeftAlt) || Input.GetKey(KeyCode.RightAlt);
            bool command = Input.GetKey(KeyCode.LeftCommand) || Input.GetKey(KeyCode.RightCommand);
            if (alt && Input.GetKeyDown(KeyCode.Return) || command && Input.GetKeyDown(KeyCode.F))
                ToggleFullscreen();

            if (Mirroring)
            {
                UpdateMirror();
                return;
            }
            if (Paused)
                return;
            if (hitstopUntil > 0 && Time.unscaledTime >= hitstopUntil)
            {
                hitstopUntil = 0;
                ApplyTimeScale();
            }
            Timer += Time.deltaTime;
            float phaseFade = State switch
            {
                Phase.Countdown => 1 - Mathf.Clamp01(Timer / .45f),
                // Fade out only when another round follows; the champion screen comes straight in.
                Phase.RoundOver when RoundWinner < 0 || Scores[RoundWinner] < RoundsToWin => Mathf.Clamp01((Timer - 3.02f) / .35f),
                _ => 0
            };
            Fade = Mathf.Max(phaseFade, transitionFade);
            rig.Intro = State == Phase.Countdown ? 1 - Mathf.Clamp01(Timer / 2.1f) : 0;
            switch (State)
            {
                case Phase.Countdown:
                {
                    int before = Mathf.FloorToInt((Timer - Time.deltaTime) / .8f);
                    int now = Mathf.FloorToInt(Timer / .8f);
                    if (now != before && now <= 2)
                        sound.Play(sound.Beep, .6f, 1, 0);
                    if (Timer >= 2.4f)
                    {
                        sound.Play(sound.Go, .7f, 1, 0);
                        Arena.ControlsLocked = false;
                        State = Phase.Fight;
                        Timer = 0;
                    }
                    break;
                }
                case Phase.Fight:
                    // Sudden death after 75 s: wind grows from the centre outward over 20 s.
                    Arena.Pressure = Mathf.Clamp01((Timer - SuddenDeathAt) / 20);
                    if (Timer >= SuddenDeathAt && Timer - Time.deltaTime < SuddenDeathAt)
                        sound.Play(sound.Go, .6f, .7f, 0);
                    if (Arena.Finished)
                    {
                        RoundWinner = Arena.Winner;
                        if (RoundWinner >= 0)
                        {
                            Scores[RoundWinner]++;
                            effects.Confetti(Arena.Get(RoundWinner).Position);
                        }
                        sound.Play(sound.Bell, .6f, 1, 0);
                        sound.Play(sound.Cheer, .45f, 1, .05f);
                        State = Phase.RoundOver;
                        Timer = 0;
                    }
                    break;
                case Phase.Results:
                    if (demo && Timer > 4)
                        Transition(StartMatch);
                    break;
                case Phase.RoundOver:
                    if (Timer > .9f && slowMotion)
                        SetSlowMotion(false);
                    if (Timer >= 3.4f)
                    {
                        if (RoundWinner >= 0 && Scores[RoundWinner] >= RoundsToWin)
                        {
                            Champion = RoundWinner;
                            State = Phase.Results;
                            Timer = 0;
                            effects.Confetti(Arena.Get(Champion).Position);
                            sound.Play(sound.Cheer, .7f, 1.05f, 0);
                        }
                        else
                            BeginRound(true);
                    }
                    break;
            }
        }

        private float nextTrace = 5;
        private int anomalies;

        // Trace mode: report bodies moving absurdly fast or with invalid positions.
        private void CheckAnomalies()
        {
            if (Arena == null || anomalies > 40)
                return;
            for (int i = 0; i < Arena.Count; i++)
            {
                Fighter fighter = Arena.Get(i);
                if (fighter.Eliminated)
                    continue;
                for (int part = 0; part < Fighter.BodyCount; part++)
                {
                    Rigidbody body = fighter.BodyAt(part);
                    Vector3 v = body.linearVelocity, p = body.position;
                    bool invalid = !float.IsFinite(p.x) || !float.IsFinite(p.y) || !float.IsFinite(p.z);
                    if (invalid || v.magnitude > 24 || body.angularVelocity.magnitude > 60)
                    {
                        anomalies++;
                        Debug.Log($"GANGFIGHT_ANOMALY t={Time.time:F2} stage={StageId} slot={i} part={part} speed={v.magnitude:F1} spin={body.angularVelocity.magnitude:F1} pos={p - Arena.Center}");
                        break;
                    }
                }
            }
        }

        private void LateUpdate()
        {
            if (Array.IndexOf(args, "--gf-trace") >= 0)
                CheckAnomalies();
            if (benchSeconds > 0)
                Bench();
            if (Arena != null && Time.time >= nextTrace && Array.IndexOf(args, "--gf-trace") >= 0)
            {
                nextTrace = Time.time + 5;
                for (int i = 0; i < Arena.Count; i++)
                {
                    Fighter f = Arena.Get(i);
                    Debug.Log($"GANGFIGHT_STATE t={Time.time:F1} slot={i} pos={f.Position - Arena.Center} vel={f.Velocity} out={f.Eliminated} " +
                        $"grounded={f.Grounded} hanging={f.Hanging} ko={f.KoTime:F1} grips={f.GripName(0)}/{f.GripName(1)} plan={Arena.BrainOf(i)?.PlanName}");
                }
            }
            if (quitAfter > 0 && Time.time >= quitAfter)
            {
                quitAfter = -1;
                Debug.Log($"GANGFIGHT_SCORES {string.Join(",", Scores)} rounds={MatchRound}");
                Application.Quit();
            }
            if (pauseAt > 0 && Time.time >= pauseAt && !Paused)
            {
                pauseAt = -1;
                TogglePause();
            }
            if (Paused)
                pausedRealTime += Time.unscaledDeltaTime;
            if (capture == null)
                return;
            // Paused time still counts for captures, so a paused screen can be photographed.
            captureClock = Time.time + pausedRealTime;
            if (captureIndex < captureTimes.Length && captureClock >= captureTimes[captureIndex])
            {
                string path = Path.Combine(capture, $"captura-{captureIndex:D3}.png");
                StartCoroutine(Capture(path));
                captureIndex++;
                if (captureIndex >= captureTimes.Length)
                    StartCoroutine(QuitSoon());
            }
        }

        private IEnumerator Capture(string path)
        {
            yield return new WaitForEndOfFrame();
            if (captureTarget)
            {
                // Batch mode does not draw cameras on its own: request the frame explicitly.
                var request = new UnityEngine.Rendering.RenderPipeline.StandardRequest { destination = captureTarget };
                if (UnityEngine.Rendering.RenderPipeline.SupportsRenderRequest(view, request))
                    UnityEngine.Rendering.RenderPipeline.SubmitRenderRequest(view, request);
                else
                    view.Render();
                RenderTexture previous = RenderTexture.active;
                RenderTexture.active = captureTarget;
                var image = new Texture2D(captureTarget.width, captureTarget.height, TextureFormat.RGB24, false);
                image.ReadPixels(new Rect(0, 0, captureTarget.width, captureTarget.height), 0, 0);
                image.Apply();
                RenderTexture.active = previous;
                File.WriteAllBytes(path, image.EncodeToPNG());
                Destroy(image);
            }
            else
                ScreenCapture.CaptureScreenshot(path);
            Fighter first = Arena.Get(0);
            Debug.Log($"GANGFIGHT_CAPTURE {path} phase={State} timer={Timer:F2} fade={Fade:F2} tick={Arena.Tick} round={MatchRound} time={Time.time:F2} " +
                $"fixed={Time.fixedTime:F2} scale={Time.timeScale} locked={Arena.ControlsLocked} p0={first.Position} v0={first.Velocity}");
        }

        private bool BenchOff(string part) => Array.IndexOf(benchOff, part) >= 0;

        // Turns off the parts named in --gf-bench-off once the stage is built.
        private void ApplyBenchOff()
        {
            benchApplied = true;
            if (BenchOff("ssao"))
                foreach (var feature in Resources.FindObjectsOfTypeAll<UnityEngine.Rendering.Universal.ScriptableRendererFeature>())
                    if (feature.GetType().Name.Contains("AmbientOcclusion"))
                        feature.SetActive(false);
            if (BenchOff("post"))
                UnityEngine.Rendering.Universal.CameraExtensions.GetUniversalAdditionalCameraData(view).renderPostProcessing = false;
            if (BenchOff("fog"))
                RenderSettings.fog = false;
            foreach (Light light in FindObjectsByType<Light>(FindObjectsInactive.Exclude, FindObjectsSortMode.None))
            {
                bool sun = light.type == LightType.Directional;
                if (sun ? BenchOff("sunshadow") : BenchOff("shadows"))
                    light.shadows = LightShadows.None;
                if (!sun && BenchOff("lights"))
                    light.enabled = false;
            }
            foreach (Renderer renderer in FindObjectsByType<Renderer>(FindObjectsInactive.Exclude, FindObjectsSortMode.None))
            {
                Material material = renderer.sharedMaterial;
                string shader = material ? material.shader.name : "";
                bool transparent = material && material.renderQueue >= 3000;
                if (BenchOff("particles") && renderer is ParticleSystemRenderer || BenchOff("mist") && shader.Contains("Mist") ||
                    BenchOff("crowd") && shader.Contains("Crowd") || BenchOff("shafts") && shader.Contains("Shaft") ||
                    BenchOff("transparent") && transparent || BenchOff("casters") && !transparent)
                {
                    if (BenchOff("casters"))
                        renderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                    else
                        renderer.enabled = false;
                }
            }
            if (BenchOff("mirror"))
                foreach (Mirror mirror in FindObjectsByType<Mirror>(FindObjectsInactive.Exclude, FindObjectsSortMode.None))
                    mirror.gameObject.SetActive(false);
            if (benchOff.Length > 0)
                Debug.Log($"GANGFIGHT_BENCH_OFF {string.Join(",", benchOff)}");
        }

        private void Bench()
        {
            if (!benchApplied && Arena != null && Time.realtimeSinceStartup > 4)
                ApplyBenchOff();
            var request = new UnityEngine.Rendering.RenderPipeline.StandardRequest { destination = benchTarget };
            UnityEngine.Rendering.RenderPipeline.SubmitRenderRequest(view, request);
            RenderTexture source = benchTarget;
            if (benchTarget.antiAliasing > 1)
            {
                benchTarget.ResolveAntiAliasedSurface(benchResolve);
                source = benchResolve;
            }
            // Wait for the GPU only every 30 frames: syncing on every frame leaves it idle between frames, so it
            // clocks down and the numbers swing by 2x between runs. The average is then the real throughput.
            if (++benchCount % 30 == 0)
            {
                RenderTexture previous = RenderTexture.active;
                RenderTexture.active = source;
                benchProbe.ReadPixels(new Rect(0, 0, 1, 1), 0, 0, false);
                RenderTexture.active = previous;
            }
            // Measure from 2 s after the stage is ready (and never before 6 s), so slow loads do not count as frames.
            float start = Mathf.Max(6, Atmosphere.StageReadyAt + 2);
            if (Atmosphere.StageReadyAt > 0 && Time.realtimeSinceStartup > start)
                benchFrames.Add(Time.unscaledDeltaTime * 1000);
            if (Atmosphere.StageReadyAt > 0 && Time.realtimeSinceStartup > start + benchSeconds)
            {
                benchFrames.Sort();
                float average = 0;
                foreach (float frame in benchFrames)
                    average += frame;
                average /= Mathf.Max(1, benchFrames.Count);
                float p95 = benchFrames.Count > 0 ? benchFrames[(int)(benchFrames.Count * .95f)] : 0;
                Debug.Log($"GANGFIGHT_BENCH stage={StageId} frames={benchFrames.Count} avg_ms={average:F2} p95_ms={p95:F2} fps={1000 / Mathf.Max(.01f, average):F0}");
                benchSeconds = -1;
                Application.Quit();
            }
        }

        private IEnumerator QuitSoon()
        {
            yield return new WaitForSecondsRealtime(.6f);
            Application.Quit();
        }
    }
}
