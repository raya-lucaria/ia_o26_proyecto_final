using System;
using System.Diagnostics;
using System.Collections.Generic;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace GangFight.Editor
{
    [InitializeOnLoad]
    public static class MiniZeroPlanningPilot
    {
        [Serializable] private sealed class Manifest
        {
            public string domain = "physx-joint-lookahead-pilot", algorithm = "short simultaneous matrix lookahead; regret matching; terminal-outcome policy/value fit",
                unity_version, processor, source_sha256, candidate_sha256, training_skipped_reason = "";
            public int benchmark_rounds = 36, selfplay_episodes = 4, final_rounds = 24,
                benchmark_completed, selfplay_completed, final_completed, replay_gate_failures, budget_fallbacks, training_examples;
            public int candidates_per_player = 4, oracle_pairs = 16, horizon_physics_ticks = 20;
            public float timeout_seconds = 8, physics_seconds = .02f;
            public double wall_seconds;
            public bool complete;
            public string execution, benchmark_source, last_error;
            public double benchmark_wall_seconds, max_editor_slice_ms;
            public int in_progress_tick, training_accepted, training_rejected, candidate_checkpoint;
            public string training_source, rejection_note;
            public double training_wall_seconds;
        }
        [Serializable] private sealed class Row
        {
            public string phase, mode, opponent, model;
            public int index;
            public MiniZero.PhysicsLookahead.Metrics metrics;
        }
        private static readonly string[] Rivals = { "chase", "edge" }, Modes = { "policy", "planar", "physx" };
        private const string Key = "GangFight.MiniZero.PlanningPilot";
        private static Manifest m;
        private static string directory, source;
        private static Stopwatch watch;
        private static MiniZero.PolicyValueNetwork baseline, candidate, currentModel;
        private static MiniZero.PhysicsLookahead experiment, pendingCleanup;
        private static IEnumerator<object> steps;
        private static StreamWriter eventWriter, exampleWriter;
        private static Row workingRow;
        private static string currentBefore;
        private static double lastSave, cleanupBegan;
        static MiniZeroPlanningPilot() => EditorApplication.playModeStateChanged += ModeChanged;
        private static string Hash(string s)
        {
            using var sha = SHA256.Create();
            return BitConverter.ToString(sha.ComputeHash(Encoding.UTF8.GetBytes(s))).Replace("-", "").ToLowerInvariant();
        }
        private static string Weights(MiniZero.PolicyValueNetwork model)
        {
            using var w = new StringWriter(System.Globalization.CultureInfo.InvariantCulture); model.Save(w); return w.ToString();
        }
        [MenuItem("GangFight/Entrenamiento/Medir busqueda simultanea y piloto AlphaZero")]
        public static void Start()
        {
            if (EditorApplication.isPlaying || m != null) throw new InvalidOperationException("Detén Play antes de medir la búsqueda.");
            if (UnityEngine.Object.FindObjectsByType<FighterContact>(FindObjectsSortMode.None).Length != 0)
                throw new InvalidOperationException("Abre Play.unity fuera del modo Play.");
            for (int i = SceneManager.sceneCount - 1; i >= 0; i--)
            {
                var scene = SceneManager.GetSceneAt(i);
                if (string.IsNullOrEmpty(scene.path))
                {
                    if (scene.isDirty || scene.rootCount != 0 || SceneManager.sceneCount == 1)
                        throw new InvalidOperationException("Guarda primero la escena sin título.");
                    EditorSceneManager.CloseScene(scene, true);
                }
            }
            directory = Path.GetFullPath("results/minizero-planning-cooperative-pilot");
            if (Directory.Exists(directory)) throw new InvalidOperationException("El piloto ya existe; se conserva sin sobrescribir.");
            if (new DriveInfo(Path.GetPathRoot(directory)).AvailableFreeSpace < 200L * 1024 * 1024)
                throw new IOException("Se necesitan al menos 200 MB libres para guardar el piloto sin perder resultados.");
            source = Resources.Load<TextAsset>("Policies/MiniZero/V3Selected").text;
            string parent = Path.GetFullPath("results/minizero-planning-validated-pilot");
            string parentJson = File.ReadAllText(Path.Combine(parent, "run.json"));
            m = JsonUtility.FromJson<Manifest>(parentJson);
            if (m.benchmark_completed != 36 || m.selfplay_completed != 0 || m.final_completed != 0 ||
                m.replay_gate_failures != 0 || m.budget_fallbacks != 0 || m.source_sha256 != Hash(source))
                throw new InvalidOperationException("La continuación necesita el benchmark congelado de 36 rondas, sin entrenamiento previo ni fallos.");
            string[] benchmarkRows = File.ReadAllLines(Path.Combine(parent, "rounds.jsonl"));
            if (benchmarkRows.Length != 36) throw new InvalidOperationException("El benchmark guardado está incompleto.");
            foreach (string line in benchmarkRows)
            {
                Row row = JsonUtility.FromJson<Row>(line);
                if (row.phase != "benchmark" || row.metrics.gate_failures != 0 || row.metrics.budget_fallbacks != 0)
                    throw new InvalidOperationException("Se rechazó una fila del benchmark de origen.");
            }
            m.execution = "cooperative-v2"; m.benchmark_source = parent; m.benchmark_wall_seconds = m.wall_seconds;
            m.wall_seconds = 0; m.complete = false; m.last_error = ""; m.in_progress_tick = 0;
            m.unity_version = Application.unityVersion; m.processor = SystemInfo.processorType;
            Directory.CreateDirectory(directory); File.WriteAllText(Path.Combine(directory, "source-frozen.txt"), source);
            File.WriteAllText(Path.Combine(directory, "benchmark-parent.json"), parentJson);
            File.Copy(Path.Combine(parent, "rounds.jsonl"), Path.Combine(directory, "rounds.jsonl"));
            foreach (string file in Directory.GetFiles(parent, "benchmark-*.jsonl"))
                File.Copy(file, Path.Combine(directory, Path.GetFileName(file)));
            File.WriteAllText(Path.Combine(directory, "run.json"), JsonUtility.ToJson(m, true));
            SessionState.SetString(Key + ".directory", directory); SessionState.SetString(Key + ".previous", SceneManager.GetActiveScene().path);
            SessionState.SetBool(Key, true); SessionState.SetBool(Key + ".cleanup", true);
            var temporary = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Additive);
            SceneManager.SetActiveScene(temporary); EditorApplication.EnterPlaymode();
        }
        [MenuItem("GangFight/Entrenamiento/Evaluar ultimo checkpoint valido de busqueda")]
        public static void EvaluateAccepted()
        {
            if (EditorApplication.isPlaying || m != null) throw new InvalidOperationException("Detén Play antes de evaluar.");
            directory = Path.GetFullPath("results/minizero-planning-cooperative-evaluated");
            if (Directory.Exists(directory)) throw new InvalidOperationException("La evaluación ya existe; se conserva.");
            string parent = Path.GetFullPath("results/minizero-planning-cooperative-pilot");
            string json = File.ReadAllText(Path.Combine(parent, "run.json"));
            Manifest prior = JsonUtility.FromJson<Manifest>(json);
            if (prior.selfplay_completed != 4 || prior.final_completed != 0 || !prior.complete)
                throw new InvalidOperationException("Se necesitan los cuatro intentos guardados y ninguna evaluación final previa.");
            source = Resources.Load<TextAsset>("Policies/MiniZero/V3Selected").text;
            if (Hash(source) != prior.source_sha256) throw new InvalidOperationException("La referencia v3 cambió.");
            int accepted = 0, last = -1;
            foreach (string line in File.ReadAllLines(Path.Combine(parent, "rounds.jsonl")))
            {
                Row row = JsonUtility.FromJson<Row>(line);
                if (row.phase == "selfplay" && row.metrics.gate_failures == 0 && row.metrics.budget_fallbacks == 0)
                { accepted++; last = Math.Max(last, row.index); }
            }
            if (accepted == 0) throw new InvalidOperationException("No hay episodios válidos para evaluar.");
            string frozen = File.ReadAllText(Path.Combine(parent, $"checkpoint-{last + 1:D2}.txt"));
            if (MiniZero.PolicyValueNetwork.Load(frozen).TrainingGames != MiniZero.PolicyValueNetwork.Load(source).TrainingGames + accepted)
                throw new InvalidOperationException("El contador de entrenamiento no coincide con los episodios válidos.");
            m = prior; m.training_source = parent; m.training_wall_seconds = prior.wall_seconds;
            m.rejection_note = prior.training_skipped_reason; m.training_skipped_reason = "";
            m.training_accepted = accepted; m.training_rejected = prior.selfplay_completed - accepted;
            m.candidate_checkpoint = last + 1; m.candidate_sha256 = Hash(frozen);
            m.wall_seconds = 0; m.last_error = ""; m.complete = false; m.in_progress_tick = 0;
            m.execution = "cooperative-v2-last-valid-evaluation";
            Directory.CreateDirectory(directory);
            foreach (string name in new[] { "source-frozen.txt", "rounds.jsonl", "search-targets.jsonl", "benchmark-parent.json" })
                File.Copy(Path.Combine(parent, name), Path.Combine(directory, name));
            foreach (string file in Directory.GetFiles(parent, "checkpoint-*.txt"))
                File.Copy(file, Path.Combine(directory, Path.GetFileName(file)));
            File.WriteAllText(Path.Combine(directory, "candidate-frozen.txt"), frozen);
            File.WriteAllText(Path.Combine(directory, "training-parent.json"), json);
            File.WriteAllText(Path.Combine(directory, "run.json"), JsonUtility.ToJson(m, true));
            SessionState.SetString(Key + ".directory", directory); SessionState.SetString(Key + ".previous", SceneManager.GetActiveScene().path);
            SessionState.SetBool(Key, true); SessionState.SetBool(Key + ".cleanup", true);
            var temporary = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Additive);
            SceneManager.SetActiveScene(temporary); EditorApplication.EnterPlaymode();
        }
        private static void ModeChanged(PlayModeStateChange mode)
        {
            if (mode == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Key, false))
            {
                directory = SessionState.GetString(Key + ".directory", "");
                m = JsonUtility.FromJson<Manifest>(File.ReadAllText(Path.Combine(directory, "run.json")));
                source = File.ReadAllText(Path.Combine(directory, "source-frozen.txt"));
                if (UnityEngine.Object.FindObjectsByType<GangFightGame>(FindObjectsSortMode.None).Length != 0)
                { UnityEngine.Debug.LogError("Active game driver: planning pilot canceled."); Stop(); return; }
                baseline = MiniZero.PolicyValueNetwork.Load(source);
                candidate = MiniZero.PolicyValueNetwork.Load(m.candidate_checkpoint > 0
                    ? File.ReadAllText(Path.Combine(directory, "candidate-frozen.txt")) : source);
                watch = Stopwatch.StartNew(); EditorApplication.update += Next;
                UnityEngine.Debug.Log("MINIZERO_PLANNING_STARTED (isolated PhysX, replay gate, frozen v3)");
            }
            if (mode == PlayModeStateChange.EnteredEditMode && SessionState.GetBool(Key + ".cleanup", false))
            {
                var previous = SceneManager.GetSceneByPath(SessionState.GetString(Key + ".previous", ""));
                if (previous.IsValid()) SceneManager.SetActiveScene(previous);
                for (int i = SceneManager.sceneCount - 1; i >= 0; i--)
                {
                    var scene = SceneManager.GetSceneAt(i);
                    if (previous.IsValid() && string.IsNullOrEmpty(scene.path) && !scene.isDirty && scene.rootCount == 0)
                        EditorSceneManager.CloseScene(scene, true);
                }
                SessionState.SetBool(Key + ".cleanup", false); AssetDatabase.Refresh();
            }
        }
        [MenuItem("GangFight/Entrenamiento/Detener piloto de busqueda")]
        public static void Stop()
        {
            EditorApplication.update -= Next; SessionState.SetBool(Key, false);
            try
            {
                steps?.Dispose(); steps = null;
                experiment?.Dispose(); experiment = null;
                eventWriter?.Dispose(); eventWriter = null;
                exampleWriter?.Dispose(); exampleWriter = null;
                if (m != null && watch != null) Save();
            }
            catch (IOException error) { UnityEngine.Debug.LogError("No se pudo guardar el último progreso: " + error.Message); }
            finally
            {
                m = null; pendingCleanup = null;
                if (EditorApplication.isPlaying) EditorApplication.ExitPlaymode();
            }
        }
        private static void Save()
        {
            m.wall_seconds = watch.Elapsed.TotalSeconds;
            string path = Path.Combine(directory, "run.json"), temporary = path + ".tmp";
            File.WriteAllText(temporary, JsonUtility.ToJson(m, true));
            File.Replace(temporary, path, null);
            lastSave = m.wall_seconds;
        }
        private static void Next()
        {
            bool visual = MiniZero.PlanningVisuals.Suppress();
            try
            {
                if (pendingCleanup != null)
                {
                    if (pendingCleanup.CleanupPending)
                    {
                        if (watch.Elapsed.TotalSeconds - cleanupBegan > 15) throw new TimeoutException("La limpieza entre episodios no terminó en 15 segundos.");
                        return;
                    }
                    pendingCleanup = null;
                }
                if (steps == null) BeginEpisode();
                if (m == null) return;
                var slice = Stopwatch.StartNew();
                bool more = steps.MoveNext();
                m.max_editor_slice_ms = Math.Max(m.max_editor_slice_ms, slice.Elapsed.TotalMilliseconds);
                m.in_progress_tick = experiment.ElapsedTicks;
                if (more)
                {
                    if (watch.Elapsed.TotalSeconds - lastSave >= 1) Save();
                    return;
                }
                CompleteEpisode();
            }
            catch (Exception error)
            {
                if (m != null) m.last_error = error.GetType().Name + ": " + error.Message;
                UnityEngine.Debug.LogException(error); Stop();
            }
            finally { MiniZero.PlanningVisuals.Restore(visual); }
        }
        private static void BeginEpisode()
        {
            if ((m.replay_gate_failures > 0 || m.budget_fallbacks > 0) && string.IsNullOrEmpty(m.candidate_sha256))
            {
                m.training_skipped_reason = "Rejected reconstruction or compute budget in cooperative self-play; candidate not published.";
                Finish(); return;
            }
            bool train = m.selfplay_completed < 4;
            int seed, seat;
            if (train)
            {
                workingRow = new Row { phase = "selfplay", index = m.selfplay_completed, mode = "physx", opponent = "selfplay", model = "candidate" };
                seed = 270001 + m.selfplay_completed; seat = m.selfplay_completed % 2; currentModel = candidate;
            }
            else
            {
                int n = m.final_completed;
                workingRow = new Row { phase = "evaluation", index = n, mode = "policy", opponent = Rivals[n % 12 / 6], model = n / 12 == 0 ? "v3" : "candidate" };
                seed = 59001 + n % 6 / 2; seat = n % 2; currentModel = n / 12 == 0 ? baseline : candidate;
            }
            currentBefore = Weights(currentModel);
            eventWriter = new StreamWriter(new FileStream(Path.Combine(directory, workingRow.phase + $"-{workingRow.index:D3}.jsonl"), FileMode.CreateNew)) { AutoFlush = true };
            exampleWriter = new StreamWriter(Path.Combine(directory, "search-targets.jsonl"), true) { AutoFlush = true };
            experiment = new MiniZero.PhysicsLookahead(currentModel, seed, seat, train ? "passive" : workingRow.opponent, 8, eventWriter.WriteLine);
            steps = experiment.RunSteps(workingRow.mode, train, line => { exampleWriter.WriteLine(line); m.training_examples++; });
            m.in_progress_tick = 0;
            UnityEngine.Debug.Log($"MINIZERO_COOPERATIVE_EPISODE {workingRow.phase} index={workingRow.index}");
        }
        private static void CompleteEpisode()
        {
            bool train = workingRow.phase == "selfplay";
            workingRow.metrics = experiment.Measurement;
            if (!train && Weights(currentModel) != currentBefore) throw new InvalidOperationException("Evaluation changed weights.");
            steps.Dispose(); steps = null;
            eventWriter.Dispose(); eventWriter = null;
            exampleWriter.Dispose(); exampleWriter = null;
            experiment.Dispose(); pendingCleanup = experiment; experiment = null;
            cleanupBegan = watch.Elapsed.TotalSeconds;
            File.AppendAllText(Path.Combine(directory, "rounds.jsonl"), JsonUtility.ToJson(workingRow) + "\n");
            m.replay_gate_failures += workingRow.metrics.gate_failures;
            m.budget_fallbacks += workingRow.metrics.budget_fallbacks;
            if (train)
            {
                m.selfplay_completed++;
                if (workingRow.metrics.gate_failures == 0 && workingRow.metrics.budget_fallbacks == 0)
                {
                    m.training_accepted++; m.candidate_checkpoint = m.selfplay_completed;
                    File.WriteAllText(Path.Combine(directory, $"checkpoint-{m.selfplay_completed:D2}.txt"), Weights(candidate));
                }
                else m.training_rejected++;
                if (m.selfplay_completed == 4 && m.replay_gate_failures == 0 && m.budget_fallbacks == 0)
                {
                    string weights = Weights(candidate); m.candidate_sha256 = Hash(weights);
                    File.WriteAllText(Path.Combine(directory, "candidate-frozen.txt"), weights);
                }
            }
            else m.final_completed++;
            Save();
            UnityEngine.Debug.Log($"MINIZERO_COOPERATIVE_PROGRESS selfplay={m.selfplay_completed}/4 final={m.final_completed}/24 gates={m.replay_gate_failures} maxSliceMs={m.max_editor_slice_ms:F1}");
            if (m.final_completed == 24) Finish();
        }
        private static void Finish()
        {
            if (Hash(Resources.Load<TextAsset>("Policies/MiniZero/V3Selected").text) != m.source_sha256 || Weights(baseline) != source)
                throw new InvalidOperationException("Frozen v3 changed.");
            if (m.final_completed == 24 && Hash(Weights(candidate)) != m.candidate_sha256)
                throw new InvalidOperationException("Candidate changed during final evaluation.");
            m.complete = true; Save(); UnityEngine.Debug.Log("MINIZERO_PLANNING_OK " + directory); Stop();
        }
    }
}
