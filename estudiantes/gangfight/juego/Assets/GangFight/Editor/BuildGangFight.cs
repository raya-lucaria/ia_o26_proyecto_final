using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace GangFight.Editor
{
    public static class BuildGangFight
    {
        private const string PlayScene = "Assets/GangFight/Scenes/Play.unity";
        private const string TrainingScene = "Assets/GangFight/Scenes/Training.unity";
        private const string ArchivedPolicies = "Assets/GangFight/Editor/ArchivedPolicies";
        private const string PlayablePolicies = "Assets/GangFight/Resources/Policies";
        private const string GeneratedPolicies = "Assets/GangFight/GeneratedTrainingPolicies";

        [MenuItem("GangFight/Abrir arena jugable")]
        public static void OpenArena()
        {
            if (EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo())
                EditorSceneManager.OpenScene(PlayScene);
        }

        [MenuItem("GangFight/Compilar/Linux para entrenamiento")]
        public static void Linux() => Build(BuildTarget.StandaloneLinux64, "builds/Linux/GangFight.x86_64", true);
        [MenuItem("GangFight/Compilar/macOS")]
        public static void Mac() => Build(BuildTarget.StandaloneOSX, "builds/macOS/GangFight.app", false);
        [MenuItem("GangFight/Compilar/macOS para entrenamiento")]
        public static void MacTraining() => Build(BuildTarget.StandaloneOSX,
            // GF_BUILD permite compilar en otra carpeta mientras una corrida usa la de siempre.
            Environment.GetEnvironmentVariable("GF_BUILD") ?? "builds/macOS-training/GangFight.app", true);
        [MenuItem("GangFight/Compilar/Windows")]
        public static void Windows() => Build(BuildTarget.StandaloneWindows64, "builds/Windows/GangFight.exe", false);
        [MenuItem("GangFight/Compilar/Windows para entrenamiento")]
        public static void WindowsTraining() =>
            Build(BuildTarget.StandaloneWindows64, "builds/Windows-training/GangFight.exe", true);

        private static void Build(BuildTarget target, string destination, bool training)
        {
            if (!BuildPipeline.IsBuildTargetSupported(BuildTargetGroup.Standalone, target))
                throw new InvalidOperationException($"Instala el módulo de compilación para {target}.");
            PlayerSettings.productName = "GangFight";
            PlayerSettings.companyName = "GangFight";
            PlayerSettings.SetScriptingBackend(UnityEditor.Build.NamedBuildTarget.Standalone, ScriptingImplementation.Mono2x);
            // Runtime-created primitive meshes and physics components must be available in player builds.
            PlayerSettings.SetManagedStrippingLevel(UnityEditor.Build.NamedBuildTarget.Standalone, ManagedStrippingLevel.Disabled);
            if (target == BuildTarget.StandaloneOSX)
                PlayerSettings.SetArchitecture(UnityEditor.Build.NamedBuildTarget.Standalone, 1);
            Directory.CreateDirectory(Path.GetDirectoryName(destination));
            var request = new BuildPlayerOptions
            {
                target = target,
                subtarget = (int)StandaloneBuildSubtarget.Player,
                scenes = training ? new[] { TrainingScene, PlayScene } : new[] { PlayScene, TrainingScene },
                locationPathName = destination,
                options = BuildOptions.StrictMode
            };
            ClearGeneratedPolicies();
            try
            {
                if (training)
                    StageArchivedPolicies();
                BuildReport result = BuildPipeline.BuildPlayer(request);
                if (result.summary.result != BuildResult.Succeeded)
                    throw new InvalidOperationException($"La compilación de {target} terminó con {result.summary.result}.");
            }
            finally
            {
                ClearGeneratedPolicies();
            }
            Debug.Log($"GANGFIGHT_BUILD_OK {destination}");
        }

        private static void StageArchivedPolicies()
        {
            var copies = Directory.GetFiles(ArchivedPolicies, "*.onnx", SearchOption.AllDirectories)
                .Select(path => path.Replace('\\', '/'))
                .Select(path => (source: path, relative: path.Substring(ArchivedPolicies.Length + 1)))
                // Evaluation projects can provide their own frozen weights under the same role.
                .Where(file => !File.Exists($"{PlayablePolicies}/{file.relative}"))
                .Select(file => (file.source, target: $"{GeneratedPolicies}/Resources/Policies/{file.relative}"))
                .ToArray();
            foreach (var file in copies)
                Directory.CreateDirectory(Path.GetDirectoryName(file.target));
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
            AssetDatabase.StartAssetEditing();
            try
            {
                foreach (var file in copies)
                    if (!AssetDatabase.CopyAsset(file.source, file.target))
                        throw new IOException($"No se pudo preparar la política histórica {file.source}.");
            }
            finally
            {
                AssetDatabase.StopAssetEditing();
            }
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
        }

        private static void ClearGeneratedPolicies()
        {
            if (!Directory.Exists(GeneratedPolicies))
                return;
            if (!AssetDatabase.IsValidFolder(GeneratedPolicies))
                AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
            if (!AssetDatabase.DeleteAsset(GeneratedPolicies))
                throw new IOException($"No se pudo limpiar {GeneratedPolicies}.");
        }
    }
}
