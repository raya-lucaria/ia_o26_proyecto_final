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
    internal sealed class MatchDirector : MonoBehaviour
    {
        internal enum Phase { Title, Setup, Controls, Countdown, Fight, RoundOver, Results }

        internal enum SeatKind { Empty, Cpu, Keyboard, KeyboardLeft, KeyboardRight, Gamepad }

        internal struct Seat
        {
            public SeatKind Kind;
            public int Level, Pad;
            // A training bot or trained policy role instead of the stage-aware CPU brawler.
            public string Role;
        }

        private static bool? champion;
        // True when a trained V4 policy is bundled as Resources/Policies/V4/Champion.
        internal static bool HasChampion => champion ??= Resources.Load<Unity.InferenceEngine.ModelAsset>(FighterAgent.ModelFolder + "/Champion");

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
        internal readonly Seat[] Seats = new Seat[4];
        internal int RoundsToWin = 3;
        internal int[] Scores = new int[4];
        internal int[] SeatOfSlot = new int[4];
        internal float Timer { get; private set; }
        internal const float SuddenDeathAt = 75;
        internal int RoundWinner { get; private set; } = -2;
        internal int Champion { get; private set; } = -1;
        internal int MatchRound { get; private set; }
        private bool slowMotion;
        private float rebuildAt = -1;
        private string capture;
        private float[] captureTimes = Array.Empty<float>();
        private int captureIndex;
        private float captureClock;
        private RenderTexture captureTarget;
        private bool demo;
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
            Seats[0] = new Seat { Kind = SeatKind.Keyboard };
            Seats[1] = new Seat { Kind = SeatKind.Cpu, Level = 2 };
            Seats[2] = new Seat { Kind = SeatKind.Cpu, Level = 2 };
            Seats[3] = new Seat { Kind = SeatKind.Empty, Level = 2 };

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
            string quit = RunOptions.Read(args, "--gf-quit-after");
            if (quit != null)
                quitAfter = float.Parse(quit, System.Globalization.CultureInfo.InvariantCulture);
            if (Array.IndexOf(args, "--gf-demo") >= 0)
            {
                demo = true;
                Seats[0] = new Seat { Kind = SeatKind.Cpu, Level = 3 };
                Seats[3] = new Seat { Kind = SeatKind.Cpu, Level = 2 };
                screen = "match";
            }
            string seatList = RunOptions.Read(args, "--gf-seats");
            if (seatList != null)
                ParseSeats(seatList);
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
                }
                screen = "match";
            }
            if (screen == "match")
                StartMatch();
            else
            {
                ShowAttract();
                State = screen switch { "setup" => Phase.Setup, "controls" => Phase.Controls, _ => Phase.Title };
            }
            sound.PlayMusic(true);
            Debug.Log($"GANGFIGHT_READY {Time.realtimeSinceStartup:F2}s");
        }

        private void ParseSeats(string list)
        {
            string[] parts = list.Split(',');
            for (int i = 0; i < 4; i++)
            {
                string part = i < parts.Length ? parts[i] : "empty";
                Seats[i] = part switch
                {
                    "keyboard" => new Seat { Kind = SeatKind.Keyboard },
                    "left" => new Seat { Kind = SeatKind.KeyboardLeft },
                    "right" => new Seat { Kind = SeatKind.KeyboardRight },
                    "pad" => new Seat { Kind = SeatKind.Gamepad },
                    "cpu1" => new Seat { Kind = SeatKind.Cpu, Level = 1 },
                    "cpu3" => new Seat { Kind = SeatKind.Cpu, Level = 3 },
                    "cpu" or "cpu2" => new Seat { Kind = SeatKind.Cpu, Level = 2 },
                    _ => new Seat { Kind = SeatKind.Empty, Level = 2 }
                };
            }
        }

        internal string StageId => Stage.Ids[StageIndex];

        private RunOptions Options(string[] roles, bool manual)
        {
            RunOptions options = RunOptions.Parse(args, true);
            options.Roles = roles;
            options.Fighters = roles.Length;
            options.Stage = StageId;
            options.Brawl = true;
            options.ManualRounds = manual;
            return options;
        }

        // Background brawl of four CPUs behind the menus.
        private void ShowAttract()
        {
            humans = null;
            RunOptions options = Options(new[] { "brawler:2", "brawler:3", "brawler:2", "brawler:1" }, false);
            UseArena(new Arena(game.transform, Vector3.zero, options, 0, null));
            rig.Orbit = true;
            Arena.ControlsLocked = false;
            for (int i = 0; i < 4; i++)
                SeatOfSlot[i] = i;
        }

        private void UseArena(Arena next)
        {
            if (Arena != null)
            {
                Destroy(Arena.Root);
                effects.Connect(null);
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
        }

        internal string NameOf(int slot)
        {
            if (Arena == null || slot < 0 || slot >= Arena.Count)
                return "";
            return Palette.All[slot % 4].Name;
        }

        internal string ControllerOf(int slot)
        {
            if (Arena == null || slot < 0 || slot >= Arena.Count)
                return "";
            if (State is Phase.Title or Phase.Setup or Phase.Controls)
                return "CPU";
            Seat seat = Seats[SeatOfSlot[slot]];
            if (seat.Kind == SeatKind.Cpu && seat.Role != null)
                return seat.Role.StartsWith("model:", StringComparison.Ordinal) ? "CPU · IA entrenada" : $"CPU · bot {seat.Role}";
            return seat.Kind switch
            {
                SeatKind.Cpu => seat.Level switch { 1 => "CPU fácil", 3 => "CPU difícil", _ => "CPU" },
                SeatKind.Gamepad => $"J{SeatOfSlot[slot] + 1} · Mando {seat.Pad + 1}",
                _ => $"J{SeatOfSlot[slot] + 1}"
            };
        }

        internal int Players => Seats.Count(seat => seat.Kind != SeatKind.Empty);

        internal void StartMatch()
        {
            var roles = new List<string>();
            var sources = new List<ICommandSource>();
            int keyboards = Seats.Count(seat => seat.Kind is SeatKind.Keyboard or SeatKind.KeyboardLeft or SeatKind.KeyboardRight);
            int pads = 0;
            for (int i = 0; i < 4; i++)
            {
                Seat seat = Seats[i];
                if (seat.Kind == SeatKind.Empty)
                    continue;
                SeatOfSlot[roles.Count] = i;
                switch (seat.Kind)
                {
                    case SeatKind.Cpu:
                        roles.Add(seat.Role != null && (!seat.Role.StartsWith("model:", StringComparison.Ordinal) || HasChampion)
                            ? seat.Role : $"brawler:{seat.Level}");
                        sources.Add(null);
                        break;
                    case SeatKind.Gamepad:
                        roles.Add("keyboard");
                        Seats[i].Pad = seat.Pad = pads++;
                        sources.Add(new GamepadCommands(seat.Pad));
                        break;
                    default:
                        roles.Add("keyboard");
                        // Two people on one keyboard split it in halves.
                        KeyboardLayout layout = seat.Kind switch
                        {
                            SeatKind.KeyboardLeft => KeyboardLayout.Left,
                            SeatKind.KeyboardRight => KeyboardLayout.Right,
                            _ => keyboards > 1 ? (sources.OfType<KeyboardCommands>().Any() ? KeyboardLayout.Right : KeyboardLayout.Left)
                                : KeyboardLayout.Full
                        };
                        sources.Add(new KeyboardCommands(layout));
                        break;
                }
            }
            while (roles.Count < 2)
            {
                SeatOfSlot[roles.Count] = roles.Count;
                roles.Add("brawler:2");
                sources.Add(null);
            }
            humans = sources.ToArray();
            UseArena(new Arena(game.transform, Vector3.zero, Options(roles.ToArray(), true), 0, null, humans));
            rig.Orbit = false;
            Scores = new int[roles.Count];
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
        }

        private void OnArenaEvent(ArenaEvent e)
        {
            if (sound == null)
                return;
            switch (e.Type)
            {
                case "punch_left_hit":
                case "punch_right_hit":
                    sound.Play(sound.Punch, .55f + Mathf.Clamp01(e.Impulse * .1f) * .4f, e.Knockout ? .8f : 1.05f);
                    break;
                case "kick_hit":
                case "headbutt_hit":
                    sound.Play(sound.Kick, .75f, e.Knockout ? .75f : .95f);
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
                case "ko":
                    sound.Play(sound.Knockout, .65f);
                    if (Arena.Stage is RingStage)
                        sound.Play(sound.Cheer, .5f);
                    break;
                case "fell":
                    sound.Play(Arena.Stage is CanalStage ? sound.Splash : sound.Fall, .6f);
                    if (State == Phase.Fight && AliveCount() <= 1)
                        SetSlowMotion(true);
                    break;
            }
        }

        private int AliveCount()
        {
            int alive = 0;
            for (int i = 0; i < Arena.Count; i++)
                if (!Arena.Get(i).Eliminated)
                    alive++;
            return alive;
        }

        private void SetSlowMotion(bool on)
        {
            slowMotion = on;
            if (!Paused)
                Time.timeScale = (on ? .35f : 1) * baseScale;
        }

        internal void TogglePause()
        {
            if (State is Phase.Title or Phase.Setup or Phase.Controls or Phase.Results)
                return;
            Paused = !Paused;
            Time.timeScale = Paused ? 0 : (slowMotion ? .35f : 1) * baseScale;
            sound.Play(sound.Click, .5f, 1, 0);
        }

        internal void RestartRound()
        {
            Paused = false;
            Arena.Restart();
            BeginRound(false);
        }

        internal void ToMenu()
        {
            Paused = false;
            Time.timeScale = baseScale;
            State = Phase.Setup;
            ShowAttract();
        }

        internal void ToTitle()
        {
            State = Phase.Title;
        }

        internal void Quit()
        {
            Application.Quit();
        }

        internal void ChangeStage(int delta)
        {
            StageIndex = (StageIndex + delta + Stage.Ids.Length) % Stage.Ids.Length;
            rebuildAt = Time.unscaledTime + .25f;
            sound.Play(sound.Click, .5f, 1, 0);
        }

        internal void ChangeSeat(int seat, int delta)
        {
            // Cycle: empty, CPU easy/normal/hard, keyboard, left half, right half, gamepads.
            var options = new List<Seat> { new() { Kind = SeatKind.Empty, Level = 2 } };
            for (int level = 1; level <= 3; level++)
                options.Add(new Seat { Kind = SeatKind.Cpu, Level = level });
            options.Add(new Seat { Kind = SeatKind.Keyboard });
            options.Add(new Seat { Kind = SeatKind.KeyboardLeft });
            options.Add(new Seat { Kind = SeatKind.KeyboardRight });
            options.Add(new Seat { Kind = SeatKind.Gamepad });
            if (HasChampion)
                options.Insert(4, new Seat { Kind = SeatKind.Cpu, Level = 2, Role = "model:Champion" });
            int current = options.FindIndex(o => o.Kind == Seats[seat].Kind && o.Role == Seats[seat].Role &&
                (o.Kind != SeatKind.Cpu || o.Level == Seats[seat].Level));
            int next = (Math.Max(0, current) + delta + options.Count) % options.Count;
            Seats[seat] = options[next];
            sound.Play(sound.Click, .5f, 1, 0);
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
            if (humans != null)
                foreach (ICommandSource source in humans)
                    source?.Poll();
            if (rebuildAt > 0 && Time.unscaledTime >= rebuildAt)
            {
                rebuildAt = -1;
                if (State is Phase.Title or Phase.Setup or Phase.Controls)
                    ShowAttract();
            }

            if (MenuInput.Pause() && State is Phase.Countdown or Phase.Fight or Phase.RoundOver)
                TogglePause();

            if (Paused)
                return;
            Timer += Time.deltaTime;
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
                        StartMatch();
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
            if (capture == null)
                return;
            captureClock = Time.time;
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
            Debug.Log($"GANGFIGHT_CAPTURE {path} phase={State} tick={Arena.Tick} round={MatchRound} time={Time.time:F2} " +
                $"fixed={Time.fixedTime:F2} scale={Time.timeScale} locked={Arena.ControlsLocked} p0={first.Position} v0={first.Velocity}");
        }

        private IEnumerator QuitSoon()
        {
            yield return new WaitForSecondsRealtime(.6f);
            Application.Quit();
        }
    }
}
