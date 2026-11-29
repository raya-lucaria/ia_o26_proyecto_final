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
    [InitializeOnLoad]
    public static class MiniZeroV2Training
    {
        [Serializable]
        private sealed class Manifest
        {
            public string domain = "physx-v2-warmup", algorithm = "episodic Monte-Carlo actor-critic; no search targets in this warm-up",
                unity_version, processor, v1_sha256, v2_sha256;
            public int training_seed = 42, train_seed_start = 100001, evaluation_seed = 32001,
                training_episodes = 512, evaluation_rounds = 120, trained, evaluated;
            public float training_timeout = 12, evaluation_timeout = 30, gamma = .97f, rate = .005f, entropy = .02f;
            public double wall_seconds;
            public bool complete;
        }
        [Serializable]
        private sealed class Row
        {
            public int index;
            public string phase, variant, opponent;
            public MiniZero.PhysicsCurriculum.Episode metrics;
        }
        private const string Key = "GangFight.MiniZero.TrainV2";
        private const string SceneName = "MiniZero v2 training temporary";
        private static Manifest metadata;
        private static string directory;
        private static MiniZero.PhysicsCurriculum trainer;
        private static MiniZero.PolicyValueNetwork baseline;
        private static Stopwatch watch;
        static MiniZeroV2Training() => EditorApplication.playModeStateChanged += ModeChanged;
        private static string Hash(string text)
        {
            using var sha = SHA256.Create();
            return BitConverter.ToString(sha.ComputeHash(Encoding.UTF8.GetBytes(text))).Replace("-", "").ToLowerInvariant();
        }
        private static string Weights(MiniZero.PolicyValueNetwork model)
        {
            var writer = new StringWriter(System.Globalization.CultureInfo.InvariantCulture); model.Save(writer); return writer.ToString();
        }
        [MenuItem("GangFight/Entrenamiento/Entrenar MiniZero v2 en fisica real")]
        public static void Start()
        {
            if (EditorApplication.isPlaying || metadata != null)
                throw new InvalidOperationException("Detén Play antes de entrenar MiniZero v2.");
            if (UnityEngine.Object.FindObjectsByType<FighterContact>(FindObjectsSortMode.None).Length != 0)
                throw new InvalidOperationException("Abre la escena Play fuera del modo Play antes de entrenar.");
            // Unity refuses additive creation while an empty untitled scene is open.
            // Close only empty, clean placeholders; never discard user objects or edits.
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
            directory = Path.GetFullPath("results/minizero-v2-physx-seed42");
            if (Directory.Exists(directory) || File.Exists("Assets/GangFight/Resources/Policies/MiniZero/V2Seed42.txt"))
                throw new InvalidOperationException("La corrida v2 ya existe; se conservan sus datos y pesos.");
            string v1 = Resources.Load<TextAsset>("Policies/MiniZero/Seed41").text;
            metadata = new Manifest { unity_version = Application.unityVersion, processor = SystemInfo.processorType,
                v1_sha256 = Hash(v1) };
            Directory.CreateDirectory(directory); File.WriteAllText(Path.Combine(directory, "v1-frozen.txt"), v1);
            File.WriteAllText(Path.Combine(directory, "run.json"), JsonUtility.ToJson(metadata, true));
            SessionState.SetBool(Key, true); SessionState.SetBool(Key + ".cleanup", true);
            SessionState.SetString(Key + ".previous", SceneManager.GetActiveScene().path);
            SessionState.SetString(Key + ".directory", directory);
            var temporary = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Additive);
            temporary.name = SceneName; SceneManager.SetActiveScene(temporary);
            EditorApplication.EnterPlaymode();
        }
        private static void ModeChanged(PlayModeStateChange mode)
        {
            if (mode == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Key, false))
            {
                directory = SessionState.GetString(Key + ".directory", "");
                metadata = JsonUtility.FromJson<Manifest>(File.ReadAllText(Path.Combine(directory, "run.json")));
                if (UnityEngine.Object.FindObjectsByType<GangFightGame>(FindObjectsSortMode.None).Length != 0)
                { UnityEngine.Debug.LogError("Unexpected live game driver: cannot train."); Stop(); return; }
                trainer = new MiniZero.PhysicsCurriculum(metadata.training_seed);
                baseline = MiniZero.PolicyValueNetwork.Load(File.ReadAllText(Path.Combine(directory, "v1-frozen.txt")));
                watch = Stopwatch.StartNew(); EditorApplication.update += Next;
                UnityEngine.Debug.Log("MINIZERO_V2_TRAIN_STARTED (real PhysX, on-policy warm-up, v1 preserved)");
            }
            if (mode == PlayModeStateChange.EnteredEditMode && SessionState.GetBool(Key + ".cleanup", false))
            {
                var previous = SceneManager.GetSceneByPath(SessionState.GetString(Key + ".previous", ""));
                if (previous.IsValid()) SceneManager.SetActiveScene(previous);
                var temporary = SceneManager.GetSceneByName(SceneName);
                if (temporary.IsValid()) EditorSceneManager.CloseScene(temporary, true);
                // Unity may restore the temporary scene under the name Untitled after Play.
                for (int i = SceneManager.sceneCount - 1; i >= 0; i--)
                {
                    var scene = SceneManager.GetSceneAt(i);
                    if (previous.IsValid() && string.IsNullOrEmpty(scene.path) && !scene.isDirty && scene.rootCount == 0)
                        EditorSceneManager.CloseScene(scene, true);
                }
                SessionState.SetBool(Key + ".cleanup", false);
                AssetDatabase.Refresh();
            }
        }
        [MenuItem("GangFight/Entrenamiento/Detener MiniZero v2")]
        public static void Stop()
        {
            EditorApplication.update -= Next; SessionState.SetBool(Key, false);
            if (metadata != null && watch != null) WriteManifest();
            metadata = null;
            if (EditorApplication.isPlaying) EditorApplication.ExitPlaymode();
        }
        private static void WriteManifest()
        {
            metadata.wall_seconds = watch.Elapsed.TotalSeconds;
            File.WriteAllText(Path.Combine(directory, "run.json"), JsonUtility.ToJson(metadata, true));
        }
        private static void Next()
        {
            try
            {
                if (metadata.trained < metadata.training_episodes)
                {
                    int episode = metadata.trained;
                    var row = new Row { index = episode, phase = "training", variant = "v2-stochastic", opponent = "passive",
                        metrics = trainer.Train(episode) };
                    File.AppendAllText(Path.Combine(directory, "training.jsonl"), JsonUtility.ToJson(row) + "\n");
                    metadata.trained++;
                    if (metadata.trained % 128 == 0)
                    {
                        File.WriteAllText(Path.Combine(directory, $"checkpoint-{metadata.trained:D4}.txt"), Weights(trainer.Network));
                        UnityEngine.Debug.Log($"MINIZERO_V2_TRAIN_PROGRESS {metadata.trained}/512");
                    }
                    if (metadata.trained == metadata.training_episodes)
                    {
                        string frozen = Weights(trainer.Network); metadata.v2_sha256 = Hash(frozen);
                        File.WriteAllText(Path.Combine(directory, "v2-frozen.txt"), frozen);
                        UnityEngine.Debug.Log("MINIZERO_V2_TRAIN_FROZEN; starting held-out evaluation with argmax, no exploration");
                    }
                }
                else
                {
                    int n = metadata.evaluated, variant = n / 60, scenario = n % 60 / 20, round = n % 20;
                    string opponent = scenario == 2 ? "chase" : "passive";
                    float distance = scenario == 0 ? 1.0f : 0;
                    var network = variant == 0 ? baseline : trainer.Network;
                    string mode = variant == 0 ? "v1-policy" : "v2-policy";
                    string log = Path.Combine(directory, $"eval-{n:D3}.jsonl");
                    MiniZero.PhysicsCurriculum.Episode result;
                    using (var writer = new StreamWriter(new FileStream(log, FileMode.CreateNew)))
                        result = MiniZero.PhysicsCurriculum.Evaluate(network, 32001 + round / 2, round % 2, distance, opponent, writer.WriteLine);
                    var row = new Row { index = n, phase = "evaluation", variant = mode,
                        opponent = scenario == 0 ? "passive-near" : opponent, metrics = result };
                    File.AppendAllText(Path.Combine(directory, "evaluation.jsonl"), JsonUtility.ToJson(row) + "\n");
                    metadata.evaluated++;
                    if (metadata.evaluated % 20 == 0) UnityEngine.Debug.Log($"MINIZERO_V2_EVAL_PROGRESS {metadata.evaluated}/120");
                }
                WriteManifest();
                if (metadata.evaluated == metadata.evaluation_rounds)
                {
                    if (Hash(Weights(trainer.Network)) != metadata.v2_sha256) throw new InvalidOperationException("Evaluation modified v2 weights.");
                    string originalV1 = Resources.Load<TextAsset>("Policies/MiniZero/Seed41").text;
                    if (Hash(originalV1) != metadata.v1_sha256) throw new InvalidOperationException("v1 reference changed.");
                    // Publish as a separate candidate, with no replacement of the v1 resource.
                    File.WriteAllText("Assets/GangFight/Resources/Policies/MiniZero/V2Seed42.txt", Weights(trainer.Network));
                    metadata.complete = true; WriteManifest();
                    UnityEngine.Debug.Log("MINIZERO_V2_TRAIN_AND_EVAL_OK " + directory);
                    Stop();
                }
            }
            catch (Exception error) { UnityEngine.Debug.LogException(error); Stop(); }
        }
    }
}
