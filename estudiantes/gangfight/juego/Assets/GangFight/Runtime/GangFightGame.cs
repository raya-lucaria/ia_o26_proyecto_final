using System;
using System.IO;
using System.Linq;
using Unity.MLAgents;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace GangFight
{
    public sealed class GangFightGame : MonoBehaviour
    {
        private const float StepSeconds = .02f;
        private RunOptions options;
        private Arena[] arenas;
        private MatchDirector director;
        private Genetic.EvolutionDriver evolution;
        private Academy academy;
        private StreamWriter events, duelEvents;
        private EvaluationFrames frames;
        private int smokeStep;
        private Vector3 smokeOrigin;
        private int sentDecisions, physicsTicks;
        private float benchmarkStart, nextBenchmark;
        private SimulationMode previousSimulation;
        private bool configured;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        private static void Boot()
        {
            string scene = SceneManager.GetActiveScene().path;
            bool playable = scene == "Assets/GangFight/Scenes/Play.unity";
            if (!playable && scene != "Assets/GangFight/Scenes/Training.unity")
                return;

            var driver = new GameObject("GangFight").AddComponent<GangFightGame>();
            if (!driver.Initialize(playable))
                driver.enabled = false;
        }

        private bool Initialize(bool playable)
        {
            try
            {
                string[] args = Environment.GetCommandLineArgs();
                options = RunOptions.Parse(args, playable);
                if (options.Dojo)
                {
                    gameObject.AddComponent<Dojo.DojoRunner>().Begin(options, args);
                    return false;
                }
                previousSimulation = Physics.simulationMode;
                Physics.simulationMode = SimulationMode.Script;
                configured = true;
                Time.fixedDeltaTime = StepSeconds;
                Application.runInBackground = !options.Session;
                // The player remembers the quality level of its last run, and headless runs leave the lowest one behind: blurry
                // textures, no reflections and one bone per vertex.
                if (Visuals.Enabled)
                    QualitySettings.SetQualityLevel(QualitySettings.names.Length - 1, true);
                if (!options.Session)
                {
                    QualitySettings.vSyncCount = 0;
                    Application.targetFrameRate = -1;
                }

                if (options.EventFile != null)
                {
                    string path = Path.GetFullPath(options.EventFile);
                    Directory.CreateDirectory(Path.GetDirectoryName(path));
                    events = new StreamWriter(new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.Read))
                    {
                        AutoFlush = true
                    };
                }

                if (options.DuelLog != null)
                {
                    string path = Path.GetFullPath(options.DuelLog);
                    Directory.CreateDirectory(Path.GetDirectoryName(path));
                    duelEvents = new StreamWriter(new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.Read))
                    {
                        AutoFlush = true
                    };
                }

                var replay = options.ReplayFile != null ? new CommandReplay(options.ReplayFile, options.ReplayRound) : null;
                if (options.Learning)
                {
                    academy = Academy.Instance;
                    if (!academy.IsCommunicatorOn)
                        throw new InvalidOperationException("El simulador de entrenamiento requiere mlagents-learn.");
                    if (Array.IndexOf(args, "--gf-seed") < 0)
                        options.Seed = UnityEngine.Random.Range(0, int.MaxValue);
                }
                else if (options.Roles.Concat(options.Rivals).Any(FighterAgent.IsModelRole) ||
                    options.Session && FighterAgent.SessionModelRoles.Any(role => FighterAgent.LoadModel(role) != null))
                {
                    academy = Academy.Instance;
                    academy.InferenceSeed = options.Seed;
                }

                arenas = new Arena[options.Arenas];
                // En evolve cada arena tiene fija una combinación de rivales del calendario (los modelos de red solo se
                // cargan al crear la arena); el asiento 0 recibe un genoma distinto en cada ronda.
                string[] layouts = options.Evolve
                    ? Genetic.Schedule.ArenaLayouts(options.Arenas, options.Rounds, Genetic.Schedule.Cycle(options.Rivals, options.SparseLast))
                    : null;
                if (!options.Session)
                    for (int i = 0; i < arenas.Length; i++)
                    {
                        RunOptions arenaOptions = layouts == null ? options
                            : options.WithRoles(new[] { "genetic" }.Concat(Genetic.Schedule.RivalsOf(layouts[i])).ToArray());
                        arenas[i] = new Arena(transform, new Vector3(i * 42, 0, 0), arenaOptions, i, Sink(), null, replay,
                            duelOutput: duelEvents == null ? null : duelEvents.WriteLine);
                    }
                int observationVersion = options.Learning ? options.ObservationVersion :
                    options.Roles.Any(ModelRoles.IsClockModel) ? 6 : options.Roles.Any(ModelRoles.IsObjectModel) ? 5 : 4;
                (string behavior, int width) = observationVersion switch
                {
                    6 => (FighterAgent.ClockBehavior, FighterAgent.ClockObservationCount),
                    5 => (FighterAgent.ObjectBehavior, FighterAgent.ObjectObservationCount),
                    _ => (FighterAgent.Behavior, FighterAgent.ObservationCount)
                };
                Debug.Log($"GANGFIGHT_INTERFACE {behavior} observations={width}");
                if (options.Session)
                {
                    // The play session builds its own arenas for menus, stages and matches.
                    director = gameObject.AddComponent<MatchDirector>();
                    director.Begin(this, options, args);
                }
                else if (!options.Learning)
                    Time.timeScale = options.Smoke ? 6 : 20;
                if (options.Evolve)
                {
                    evolution = new Genetic.EvolutionDriver(options, arenas, layouts);
                    Time.timeScale = 100;
                    Time.maximumDeltaTime = 1;
                }

                if (Academy.IsInitialized)
                {
                    academy = Academy.Instance;
                    academy.AutomaticSteppingEnabled = false;
                    academy.EnvironmentStep();
                    if (options.Learning)
                        academy.OnEnvironmentReset += ResetArenas;
                }
                if (options.FrameDirectory != null)
                    frames = new EvaluationFrames(transform, arenas[0], options);
                benchmarkStart = Time.realtimeSinceStartup;
                nextBenchmark = benchmarkStart + 60;
                return true;
            }
            catch (Exception error)
            {
                Debug.LogException(error);
                Application.Quit(1);
                return false;
            }
        }

        private static void ConfigureView(Camera camera, Arena arena)
        {
            camera.clearFlags = CameraClearFlags.SolidColor;
            camera.backgroundColor = new Color(.086f, .116f, .17f);
            camera.fieldOfView = 32;
            camera.transform.position = arena.Center + new Vector3(0, 1.66f, -3.6f) * arena.HalfSize;
            Vector3 aim = arena.Center + Vector3.up * .85f;
            camera.transform.rotation = Quaternion.LookRotation(aim - camera.transform.position, Vector3.up);
        }

        private Action<string> Sink() => events == null ? null : events.WriteLine;

        internal void UseArena(Arena arena) => arenas[0] = arena;

        private void ResetArenas()
        {
            foreach (Arena arena in arenas)
            {
                arena.RecordDuelProgress();
                arena.Reset();
            }
        }

        private void LateUpdate()
        {
            if (!Visuals.Enabled)
                return;
            Smoothing.Apply();
            if (director != null)
                arenas[0]?.UpdateVisuals(Time.deltaTime);
        }

        private void FixedUpdate()
        {
            try
            {
                // A computer that joined a network match shows the host's physics instead of running its own.
                if (director != null && director.Mirroring)
                    return;
                foreach (Arena arena in arenas)
                    arena.Prepare();
                academy?.EnvironmentStep();
                foreach (Arena arena in arenas)
                    arena.Apply(StepSeconds);
                Physics.Simulate(StepSeconds);
                if (Visuals.Enabled)
                    Smoothing.Capture();
                foreach (Arena arena in arenas)
                    arena.Resolve(StepSeconds);
                director?.AfterPhysicsStep();
                frames?.Capture(arenas[0]);

                if (options.Evaluate && (arenas[0].Finished || arenas[0].Recovery?.Finished == true))
                {
                    events?.Flush();
                    frames?.Report(arenas[0].ElapsedTicks);
                    enabled = false;
                    Application.Quit();
                }
                else if (evolution != null && !evolution.Step())
                {
                    enabled = false;
                    Application.Quit(0);
                }
                else if (options.Smoke)
                    TestSimulation();
                else if (options.BrawlSmoke)
                {
                    if (Environment.GetCommandLineArgs().Contains("--gf-duel-smoke"))
                        DuelRewardSmoke.Run(transform);
                    else
                        new BrawlSmoke(transform).Run();
                    enabled = false;
                    Application.Quit();
                }
                else if (options.Learning)
                    Benchmark();
            }
            catch (Exception error)
            {
                Debug.LogException(error);
                enabled = false;
                Application.Quit(1);
            }
        }

        private void Benchmark()
        {
            physicsTicks += arenas.Length;
            foreach (Arena arena in arenas)
                sentDecisions += arena.TakeLearnerDecisions();
            float now = Time.realtimeSinceStartup;
            if (now < nextBenchmark)
                return;

            float elapsed = now - benchmarkStart;
            string quantity = options.SelfPlay ? "PolicyDecisionsPerSecond" : "LearnerDecisionsPerSecond";
            academy.StatsRecorder.Add($"GangFight/{quantity}", sentDecisions / elapsed);
            academy.StatsRecorder.Add("GangFight/ArenaTicksPerSecond", physicsTicks / elapsed);
            Debug.Log($"GangFight · {sentDecisions / elapsed:F1} decisiones/s, {physicsTicks / elapsed:F1} pasos físicos/s");
            sentDecisions = physicsTicks = 0;
            benchmarkStart = now;
            nextBenchmark = now + 60;
        }

        private void TestSimulation()
        {
            Arena first = arenas[0];
            Arena second = arenas[1];
            smokeStep++;
            if (smokeStep == 1)
            {
                var command = new FighterCommand(-1, 1, (FighterButtons)63);
                var values = new Unity.MLAgents.Actuators.ActionSegment<int>(new[] { 1, 2, 1, 1, 1, 1, 1, 1 });
                var decoded = FighterAgent.Decode(values);
                Require(command.X == decoded.X && command.Z == decoded.Z && command.Buttons == decoded.Buttons, "command parity");
                var valuesWritten = new float[FighterAgent.ObservationCount];
                Require(FighterAgent.WriteObservations(first, first.Get(0), valuesWritten) == FighterAgent.ObservationCount,
                    "observation count");
                for (int i = 0; i < valuesWritten.Length; i++)
                    Require(!float.IsNaN(valuesWritten[i]) && !float.IsInfinity(valuesWritten[i]), "finite observations");
                first.Get(0).ReceiveImpact(10);
                Require(first.Get(0).KoTime > 0 && first.AliveMask == 15, "KO without elimination");
            }
            if (smokeStep == 104)
            {
                Require(first.Get(0).KoTime == 0 && !first.Finished, "KO recovery");
                first.Get(0).SetTestPosition(first.Center + Vector3.down * 3);
                first.Get(1).SetTestPosition(first.Center + Vector3.down * 3);
            }
            if (smokeStep == 105)
            {
                Require(first.AliveMask == 12 && !first.Finished && second.AliveMask == 15, "two falls and arena isolation");
                first.Get(2).SetTestPosition(first.Center + Vector3.down * 3);
                second.Get(0).SetTestPosition(second.Center + Vector3.down * 3);
                second.Get(1).SetTestPosition(second.Center + Vector3.down * 3);
                second.Get(2).SetTestPosition(second.Center + Vector3.down * 3);
                second.Get(3).SetTestPosition(second.Center + Vector3.down * 3);
            }
            if (smokeStep == 106)
            {
                Require(first.Finished && first.Winner == 3, "last survivor");
                Require(second.Finished && second.Winner == -1, "simultaneous draw");
                first.Reset();
                Require(first.AliveMask == 15 && !first.Finished, "round reset");
                first.Get(0).Reset(first.Center, Vector3.right);
                for (int i = 1; i < first.Count; i++)
                    first.Get(i).SetTestPosition(first.Center + new Vector3(-3, 1.04f, (i - 2) * 1.5f));
            }
            if (smokeStep == 133)
            {
                smokeOrigin = first.Get(0).Position;
                first.Get(0).SetCommand(new FighterCommand(1, 0));
            }
            if (smokeStep == 160)
            {
                Require(first.Get(0).Position.x - smokeOrigin.x > .20f, "movement from shared controls");
                Require(first.Get(0).CanJump, "settled fighter grounded");
                smokeOrigin = first.Get(0).Position;
                first.Get(0).SetCommand(new FighterCommand(0, 0, FighterButtons.Jump));
            }
            if (smokeStep == 171)
            {
                Require(first.Get(0).Position.y - smokeOrigin.y > .15f, "jump from shared controls");
                var camera = new GameObject("Cámara de prueba").AddComponent<Camera>();
                camera.enabled = false;
                camera.aspect = 4f / 3;
                ConfigureView(camera, first);
                foreach (int x in new[] { -1, 1 })
                    foreach (int z in new[] { -1, 1 })
                    {
                        Vector3 corner = first.Center + new Vector3(x, 0, z) * first.HalfSize;
                        Vector3 visible = camera.WorldToViewportPoint(corner);
                        Require(visible.x is > 0 and < 1 && visible.y is > 0 and < 1 && visible.z > 0,
                            "fixed sideline camera frames the arena");
                    }
                Destroy(camera.gameObject);
                new CombatSmoke(transform).Run();
                Debug.Log("GANGFIGHT_SMOKE_OK");
                enabled = false;
                Application.Quit();
            }
        }

        private static void Require(bool condition, string name)
        {
            if (!condition)
                throw new InvalidOperationException($"GangFight smoke failed: {name}");
        }

        private void OnDestroy()
        {
            if (academy != null)
            {
                academy.OnEnvironmentReset -= ResetArenas;
                if (Academy.IsInitialized && !academy.AutomaticSteppingEnabled)
                    academy.AutomaticSteppingEnabled = true;
            }
            if (configured)
            {
                Physics.simulationMode = previousSimulation;
                Time.timeScale = 1;
            }
            if (duelEvents != null && arenas != null)
                foreach (Arena arena in arenas)
                    arena?.RecordDuelProgress();
            duelEvents?.Dispose();
            events?.Dispose();
            frames?.Dispose();
        }
    }
}
