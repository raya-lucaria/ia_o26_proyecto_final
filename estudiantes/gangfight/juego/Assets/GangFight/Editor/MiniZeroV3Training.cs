using System;
using System.Diagnostics;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace GangFight.Editor
{
    // Three stochastic continuations of frozen v2. Selection uses validation only.
    [InitializeOnLoad]
    public static class MiniZeroV3Training
    {
        [Serializable] private sealed class Manifest
        {
            public string domain = "physx-v3-mixed", algorithm = "episodic Monte-Carlo actor-critic; fixed historical opponent, no MCTS targets",
                unity_version, processor, v2_sha256, v3_sha256;
            public int[] seeds = { 43, 44, 45 }, selected_checkpoints = new int[3];
            public float[] validation_scores = { -1, -1, -1 };
            public int episodes_per_run = 768, checkpoint_interval = 256, validation_rounds_per_checkpoint = 32,
                final_rounds = 640, run, trained, validation_round, evaluated, selected_run;
            public float checkpoint_score;
            public double wall_seconds;
            public bool validating, complete;
        }
        [Serializable] private sealed class Row
        {
            public int run, checkpoint, index;
            public string phase, opponent;
            public MiniZero.PhysicsCurriculum.Episode metrics;
        }
        private const string Key = "GangFight.MiniZero.TrainV3", SceneName = "MiniZero v3 temporary";
        private static readonly string[] Rivals = { "passive", "chase", "edge", "minizero-v2-policy" };
        private static Manifest m;
        private static string directory, initial;
        private static MiniZero.PhysicsCurriculum trainer;
        private static MiniZero.PolicyValueNetwork[] finalModels;
        private static Stopwatch watch;
        static MiniZeroV3Training() => EditorApplication.playModeStateChanged += ModeChanged;
        private static string Hash(string value)
        {
            using var sha = SHA256.Create();
            return BitConverter.ToString(sha.ComputeHash(Encoding.UTF8.GetBytes(value))).Replace("-", "").ToLowerInvariant();
        }
        private static string Weights(MiniZero.PolicyValueNetwork network)
        {
            using var writer = new StringWriter(System.Globalization.CultureInfo.InvariantCulture);
            network.Save(writer); return writer.ToString();
        }
        [MenuItem("GangFight/Entrenamiento/Entrenar MiniZero v3 con rivales variados")]
        public static void Start()
        {
            if (EditorApplication.isPlaying || m != null) throw new InvalidOperationException("Detén Play antes de entrenar v3.");
            for (int i = SceneManager.sceneCount - 1; i >= 0; i--)
            {
                var scene = SceneManager.GetSceneAt(i);
                if (string.IsNullOrEmpty(scene.path))
                {
                    if (scene.isDirty || scene.rootCount != 0 || SceneManager.sceneCount == 1)
                        throw new InvalidOperationException("Guarda la escena sin título antes de entrenar.");
                    EditorSceneManager.CloseScene(scene, true);
                }
            }
            directory = Path.GetFullPath("results/minizero-v3-mixed");
            if (Directory.Exists(directory) || File.Exists("Assets/GangFight/Resources/Policies/MiniZero/V3Selected.txt"))
                throw new InvalidOperationException("La corrida v3 ya existe; no se sobrescribe.");
            initial = Resources.Load<TextAsset>("Policies/MiniZero/V2Seed42").text;
            m = new Manifest { unity_version = Application.unityVersion, processor = SystemInfo.processorType, v2_sha256 = Hash(initial) };
            Directory.CreateDirectory(directory); File.WriteAllText(Path.Combine(directory, "v2-frozen.txt"), initial);
            File.WriteAllText(Path.Combine(directory, "run.json"), JsonUtility.ToJson(m, true));
            SessionState.SetBool(Key, true); SessionState.SetBool(Key + ".cleanup", true);
            SessionState.SetString(Key + ".directory", directory);
            SessionState.SetString(Key + ".previous", SceneManager.GetActiveScene().path);
            var temporary = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Additive);
            temporary.name = SceneName; SceneManager.SetActiveScene(temporary); EditorApplication.EnterPlaymode();
        }
        private static void ModeChanged(PlayModeStateChange mode)
        {
            if (mode == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Key, false))
            {
                directory = SessionState.GetString(Key + ".directory", "");
                m = JsonUtility.FromJson<Manifest>(File.ReadAllText(Path.Combine(directory, "run.json")));
                if (UnityEngine.Object.FindObjectsByType<GangFightGame>(FindObjectsSortMode.None).Length != 0)
                { UnityEngine.Debug.LogError("Live game driver present; training canceled."); Stop(); return; }
                initial = File.ReadAllText(Path.Combine(directory, "v2-frozen.txt"));
                NewTrainer(); watch = Stopwatch.StartNew(); EditorApplication.update += Next;
                UnityEngine.Debug.Log("MINIZERO_V3_STARTED: three runs, fixed opponents, validation before final test");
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
        private static void NewTrainer()
        {
            var network = MiniZero.PolicyValueNetwork.Load(initial); network.Seed = m.seeds[m.run];
            trainer = new MiniZero.PhysicsCurriculum(network);
        }
        [MenuItem("GangFight/Entrenamiento/Detener MiniZero v3")]
        public static void Stop()
        {
            EditorApplication.update -= Next; SessionState.SetBool(Key, false);
            if (m != null && watch != null) Save(); m = null;
            if (EditorApplication.isPlaying) EditorApplication.ExitPlaymode();
        }
        private static void Save()
        {
            m.wall_seconds = watch.Elapsed.TotalSeconds;
            File.WriteAllText(Path.Combine(directory, "run.json"), JsonUtility.ToJson(m, true));
        }
        private static void Append(Row row) => File.AppendAllText(Path.Combine(directory, row.phase + ".jsonl"), JsonUtility.ToJson(row) + "\n");
        private static void Next()
        {
            try
            {
                if (m.run < 3)
                {
                    if (m.validating) Validate();
                    else
                    {
                        int episode = m.trained;
                        Append(new Row { run = m.run, checkpoint = episode + 1, index = episode, phase = "training",
                            opponent = Rivals[episode / 2 % 4], metrics = trainer.TrainMixed(episode, m.seeds[m.run]) });
                        m.trained++;
                        if (m.trained % 256 == 0)
                        {
                            File.WriteAllText(Path.Combine(directory, $"run-{m.run}-checkpoint-{m.trained:D4}.txt"), Weights(trainer.Network));
                            m.validating = true; m.validation_round = 0; m.checkpoint_score = 0;
                            UnityEngine.Debug.Log($"MINIZERO_V3_TRAIN run={m.run} episodes={m.trained}/768; validation");
                        }
                    }
                }
                else FinalTest();
                if (m != null) Save();
            }
            catch (Exception error) { UnityEngine.Debug.LogException(error); Stop(); }
        }
        private static void Validate()
        {
            int n = m.validation_round;
            var result = MiniZero.PhysicsCurriculum.Evaluate(trainer.Network, 42001 + n % 8 / 2, n % 2, 0, Rivals[n / 8], null);
            Append(new Row { run = m.run, checkpoint = m.trained, index = n, phase = "validation", opponent = Rivals[n / 8], metrics = result });
            m.checkpoint_score += result.winner == 0 ? 1 : result.winner == 1 ? 0 : .5f;
            m.validation_round++;
            if (m.validation_round != 32) return;
            float score = m.checkpoint_score / 32;
            if (score > m.validation_scores[m.run])
            {
                m.validation_scores[m.run] = score; m.selected_checkpoints[m.run] = m.trained;
                File.WriteAllText(Path.Combine(directory, $"run-{m.run}-selected.txt"), Weights(trainer.Network));
            }
            m.validating = false;
            if (m.trained != 768) return;
            m.run++; m.trained = 0;
            if (m.run < 3) NewTrainer();
            else
            {
                m.selected_run = 0;
                for (int i = 1; i < 3; i++) if (m.validation_scores[i] > m.validation_scores[m.selected_run]) m.selected_run = i;
                finalModels = new MiniZero.PolicyValueNetwork[4]; finalModels[0] = MiniZero.PolicyValueNetwork.Load(initial);
                for (int i = 0; i < 3; i++) finalModels[i + 1] = MiniZero.PolicyValueNetwork.Load(File.ReadAllText(Path.Combine(directory, $"run-{i}-selected.txt")));
                string selected = Weights(finalModels[m.selected_run + 1]); m.v3_sha256 = Hash(selected);
                File.WriteAllText(Path.Combine(directory, "v3-frozen.txt"), selected);
                UnityEngine.Debug.Log($"MINIZERO_V3_SELECTION_FROZEN run={m.selected_run}; starting final test");
            }
        }
        private static void FinalTest()
        {
            int n = m.evaluated, variant = n / 160, cell = n % 160 / 40, round = n % 40;
            string before = Weights(finalModels[variant]);
            MiniZero.PhysicsCurriculum.Episode result;
            using (var writer = new StreamWriter(new FileStream(Path.Combine(directory, $"eval-{n:D3}.jsonl"), FileMode.CreateNew)))
                result = MiniZero.PhysicsCurriculum.Evaluate(finalModels[variant], 52001 + round / 2, round % 2, 0, Rivals[cell], writer.WriteLine);
            if (Weights(finalModels[variant]) != before) throw new InvalidOperationException("Final evaluation modified weights.");
            Append(new Row { run = variant - 1, checkpoint = variant == 0 ? 512 : m.selected_checkpoints[variant - 1],
                index = n, phase = "evaluation", opponent = Rivals[cell], metrics = result });
            m.evaluated++;
            if (m.evaluated % 40 == 0) UnityEngine.Debug.Log($"MINIZERO_V3_EVAL {m.evaluated}/640");
            if (m.evaluated != 640) return;
            if (Hash(Resources.Load<TextAsset>("Policies/MiniZero/V2Seed42").text) != m.v2_sha256)
                throw new InvalidOperationException("v2 baseline changed.");
            string selected = Weights(finalModels[m.selected_run + 1]);
            if (Hash(selected) != m.v3_sha256) throw new InvalidOperationException("Selected candidate changed.");
            File.WriteAllText("Assets/GangFight/Resources/Policies/MiniZero/V3Selected.txt", selected);
            m.complete = true; Save(); UnityEngine.Debug.Log("MINIZERO_V3_OK " + directory); Stop();
        }
    }
}
