using System;
using System.Diagnostics;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine.SceneManagement;
using UnityEngine;

namespace GangFight.Editor
{
    // A native Editor batch avoids the display/session requirements of macOS player subprocesses.
    [InitializeOnLoad]
    public static class MiniZeroEditorBenchmark
    {
        [Serializable]
        private sealed class Manifest
        {
            public string domain = "unity-editor-physx-v1", unity_version, model_sha256, processor;
            public int rounds_per_cell = 40, seed = 9001, simulations = 32, completed_rounds;
            public double wall_seconds;
            public bool complete;
        }
        private static readonly string[] Modes = { "minizero-random", "minizero-policy", "minizero" };
        private static readonly string[] Rivals = { "passive", "random", "chase", "edge" };
        private static string directory;
        private static int number;
        private static Manifest metadata;
        private static Stopwatch watch;
        private const string Key = "GangFight.MiniZero.Measure";
        private const string TemporaryScene = "MiniZero benchmark temporary";
        static MiniZeroEditorBenchmark() => EditorApplication.playModeStateChanged += ModeChanged;
        private static void ModeChanged(PlayModeStateChange mode)
        {
            if (mode == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Key, false))
            {
                directory = SessionState.GetString(Key + ".directory", "");
                metadata = JsonUtility.FromJson<Manifest>(File.ReadAllText(Path.Combine(directory, "editor-run.json")));
                number = metadata.completed_rounds; watch = Stopwatch.StartNew();
                if (UnityEngine.Object.FindObjectsByType<GangFightGame>(FindObjectsSortMode.None).Length != 0)
                {
                    UnityEngine.Debug.LogError("A live game driver would contaminate physics measurement; aborting.");
                    Cancel(); return;
                }
                EditorApplication.update += Next;
                UnityEngine.Debug.Log("MINIZERO_EDITOR_PLAYMODE_STARTED (collision callbacks enabled)");
            }
            if (mode == PlayModeStateChange.EnteredEditMode && SessionState.GetBool(Key + ".cleanup", false))
            {
                var temporary = SceneManager.GetSceneByName(TemporaryScene);
                var previous = SceneManager.GetSceneByPath(SessionState.GetString(Key + ".previous", ""));
                if (previous.IsValid()) SceneManager.SetActiveScene(previous);
                if (temporary.IsValid()) EditorSceneManager.CloseScene(temporary, true);
                SessionState.SetBool(Key + ".cleanup", false);
            }
        }

        [MenuItem("GangFight/Pruebas/Medir MiniZero 480 rondas")]
        public static void Start()
        {
            if (EditorApplication.isPlaying || metadata != null)
                throw new InvalidOperationException("Detén Play y espera a que termine cualquier medición anterior.");
            if (UnityEngine.Object.FindObjectsByType<FighterContact>(FindObjectsSortMode.None).Length != 0)
                throw new InvalidOperationException("La escena contiene luchadores activos: abre Play.unity fuera de Play.");
            directory = Path.GetFullPath("results/minizero-unity-editor-v1");
            if (Directory.Exists(directory))
                throw new InvalidOperationException("Ya existe results/minizero-unity-editor-v1; conserva esa corrida antes de iniciar otra.");
            var model = Resources.Load<TextAsset>("Policies/MiniZero/Seed41");
            // Resource path is public data; the model's own schema is validated by the runtime.
            if (!model) throw new InvalidOperationException("Missing frozen MiniZero model.");
            using var sha = SHA256.Create();
            metadata = new Manifest { unity_version = Application.unityVersion, processor = SystemInfo.processorType,
                model_sha256 = BitConverter.ToString(sha.ComputeHash(Encoding.UTF8.GetBytes(model.text))).Replace("-", "").ToLowerInvariant() };
            Directory.CreateDirectory(directory); number = 0; watch = Stopwatch.StartNew();
            WriteManifest();
            SessionState.SetBool(Key, true);
            SessionState.SetBool(Key + ".cleanup", true);
            SessionState.SetString(Key + ".directory", directory);
            SessionState.SetString(Key + ".previous", SceneManager.GetActiveScene().path);
            var temporary = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Additive);
            temporary.name = TemporaryScene;
            SceneManager.SetActiveScene(temporary);
            UnityEngine.Debug.Log("MINIZERO_EDITOR_BENCHMARK_STARTED " + directory);
            EditorApplication.EnterPlaymode();
        }
        [MenuItem("GangFight/Pruebas/Detener medicion MiniZero")]
        public static void Cancel()
        {
            SessionState.SetBool(Key, false);
            EditorApplication.update -= Next;
            if (metadata != null) { WriteManifest(); metadata = null; }
            if (EditorApplication.isPlaying) EditorApplication.ExitPlaymode();
            UnityEngine.Debug.LogWarning("MINIZERO_EDITOR_BENCHMARK_CANCELED (partial data retained)");
        }
        private static void WriteManifest()
        {
            metadata.completed_rounds = number; metadata.wall_seconds = watch.Elapsed.TotalSeconds;
            File.WriteAllText(Path.Combine(directory, "editor-run.json"), JsonUtility.ToJson(metadata, true));
        }
        private static void Next()
        {
            try
            {
                int cell = number / 40, round = number % 40;
                string mode = Modes[cell / 4], rival = Rivals[cell % 4];
                string cellPath = Path.Combine(directory, mode + "-vs-" + rival);
                Directory.CreateDirectory(cellPath);
                string path = Path.Combine(cellPath, $"round-{round:D4}.jsonl");
                using (var writer = new StreamWriter(new FileStream(path, FileMode.CreateNew)))
                    MiniZero.PhysicsBenchmark.Round(9001 + round / 2, round % 2, mode, rival, 32, writer.WriteLine);
                number++; WriteManifest();
                if (number % 40 == 0) UnityEngine.Debug.Log($"MINIZERO_EDITOR_PROGRESS {number}/480 seconds={watch.Elapsed.TotalSeconds:F1}");
                if (number == 480)
                {
                    EditorApplication.update -= Next; metadata.complete = true; WriteManifest(); metadata = null;
                    UnityEngine.Debug.Log("MINIZERO_EDITOR_BENCHMARK_OK " + directory);
                    SessionState.SetBool(Key, false);
                    EditorApplication.ExitPlaymode();
                }
            }
            catch (Exception error)
            {
                EditorApplication.update -= Next; WriteManifest(); metadata = null;
                UnityEngine.Debug.LogException(error);
                SessionState.SetBool(Key, false);
                if (EditorApplication.isPlaying) EditorApplication.ExitPlaymode();
            }
        }
    }
}
