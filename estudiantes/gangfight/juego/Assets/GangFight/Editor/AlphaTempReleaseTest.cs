using System;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;
using GangFight.MiniZero;
namespace GangFight.Editor
{
    [InitializeOnLoad] public static class AlphaTempReleaseTest
    {
        private const string Key="GangFight.AlphaTempReleaseTest",Root="results/alphatemp-release-test-v1";
        private static int index;private static string parent;
        static AlphaTempReleaseTest()=>EditorApplication.playModeStateChanged+=Mode;
        [MenuItem("GangFight/Pruebas/AlphaTemp - test final 96 duelos")]
        public static void Start()
        {
            if(EditorApplication.isPlaying)throw new InvalidOperationException("Detén Play antes del test");
            if(Directory.Exists(Root))throw new InvalidOperationException("El test ya existe; no repetir ni seleccionar con test");
            for(int i=SceneManager.sceneCount-1;i>=0;i--){var s=SceneManager.GetSceneAt(i);if(string.IsNullOrEmpty(s.path)&&!s.isDirty&&s.rootCount==0&&SceneManager.sceneCount>1)EditorSceneManager.CloseScene(s,true);else if(s.isDirty||string.IsNullOrEmpty(s.path))throw new InvalidOperationException("Guarda las escenas antes del test");}
            Directory.CreateDirectory(Root);SessionState.SetBool(Key,true);SessionState.SetString(Key+".previous",SceneManager.GetActiveScene().path);SessionState.SetInt(Key+".index",0);
            var scene=EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Additive);SceneManager.SetActiveScene(scene);EditorApplication.EnterPlaymode();
        }
        private static void Mode(PlayModeStateChange mode)
        {
            if(mode==PlayModeStateChange.EnteredPlayMode&&SessionState.GetBool(Key,false))
            {index=SessionState.GetInt(Key+".index",0);parent=File.ReadAllText("training/minizero/alphatemp-v1/parent-frozen.txt");EditorApplication.update+=Next;}
            if(mode==PlayModeStateChange.ExitingPlayMode)EditorApplication.update-=Next;
            if(mode==PlayModeStateChange.EnteredEditMode&&SessionState.GetBool(Key+".cleanup",false))
            {var previous=SceneManager.GetSceneByPath(SessionState.GetString(Key+".previous",""));if(previous.IsValid())SceneManager.SetActiveScene(previous);for(int i=SceneManager.sceneCount-1;i>=0;i--){var s=SceneManager.GetSceneAt(i);if(previous.IsValid()&&string.IsNullOrEmpty(s.path)&&!s.isDirty&&s.rootCount==0)EditorSceneManager.CloseScene(s,true);}SessionState.SetBool(Key+".cleanup",false);}
        }
        private static void Next()
        {
            try
            {
                int n=index%48;string[] rivals={"chase","edge","brawler:3","genetic:Duelo"};var row=AlphaTempDiagnostics.RunCase(index>=48,parent,18001000+n/8,n%2,rivals[n/2%4]);
                File.WriteAllText(Root+"/case-"+index.ToString("D3")+".json",JsonUtility.ToJson(row,true));index++;SessionState.SetInt(Key+".index",index);
                if(index==96){File.WriteAllText(Root+"/complete.txt","Frozen checkpoint 32, no selection with test\n");UnityEngine.Debug.Log("ALPHATEMP_RELEASE_TEST_COMPLETE cases=96");Stop();}
            }
            catch(Exception e){UnityEngine.Debug.LogException(e);Stop();}
        }
        private static void Stop(){EditorApplication.update-=Next;SessionState.SetBool(Key,false);SessionState.SetBool(Key+".cleanup",true);if(EditorApplication.isPlaying)EditorApplication.ExitPlaymode();}
    }
}
